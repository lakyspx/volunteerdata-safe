"""Reading the CSV, deciding what each column is, and checking data quality."""
import io
from collections import Counter
from dataclasses import dataclass
from datetime import date

import pandas as pd

from .detectors import EMAIL_RE, PHONE_RE, age_on, find_in_text, iin_is_valid, parse_date

DIRECT_KINDS = {"name", "phone", "email", "iin", "birth_date", "address", "health"}
EMPTY_VALUES = {"", "-", "нет", "жоқ", "no", "none", "n/a", "nan"}

# Checked in this order, so "email_address" becomes email, not address.
HEADER_HINTS = [
    ("iin", ("iin", "иин")),
    ("email", ("email", "e-mail", "почта")),
    ("phone", ("phone", "телефон", "тел.", "mobile")),
    ("birth_date", ("birth", "рожд", "dob")),
    ("address", ("address", "адрес")),
    ("health", ("health", "medical", "здоров", "медицин")),
    ("contact_text", ("emergency", "экстрен")),
    ("name", ("name", "фио", "имя")),
]

WHOLE_VALUE_CHECKS = {
    "email": lambda v: EMAIL_RE.fullmatch(v) is not None,
    "phone": lambda v: PHONE_RE.fullmatch(v) is not None,
    "iin": iin_is_valid,
}


@dataclass(frozen=True)
class CellFinding:
    row: int
    column: str
    kind: str
    start: int
    end: int
    text: str
    location: str  # "column" if the whole cell is personal data, "text" if found inside text


def is_empty(value):
    return str(value).strip().lower() in EMPTY_VALUES


def load_csv(raw: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        first_line = text.splitlines()[0] if text else ""
        sep = ";" if first_line.count(";") > first_line.count(",") else ","
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, sep=sep)
        df.columns = [c.strip() for c in df.columns]
        return df.reset_index(drop=True)
    raise ValueError("Could not read the file. Please save it as CSV (UTF-8).")


def classify_column(header, values, use_headers=True):
    if use_headers:
        h = header.strip().lower()
        for kind, hints in HEADER_HINTS:
            if any(hint in h for hint in hints):
                return kind

    filled = [str(v).strip() for v in values if not is_empty(v)]
    if not filled:
        return "other"
    if sum(len(v) for v in filled) / len(filled) > 40:
        return "free_text"
    for kind, check in WHOLE_VALUE_CHECKS.items():
        if sum(1 for v in filled if check(v)) / len(filled) >= 0.6:
            return kind
    return "other"


def known_names(df, column_types):
    names = set()
    for column, ctype in column_types.items():
        if ctype != "name":
            continue
        for value in df[column]:
            for token in str(value).split():
                token = token.strip(".,").lower()
                if len(token) >= 3 and token.isalpha():
                    names.add(token)
    return frozenset(names)


def scan_table(df, use_headers=True, extra_names=frozenset()):
    df = df.fillna("").astype(str).reset_index(drop=True)
    column_types = {c: classify_column(c, df[c].tolist(), use_headers) for c in df.columns}
    names = known_names(df, column_types) | frozenset(extra_names)

    findings = []
    for column, ctype in column_types.items():
        for row, value in enumerate(df[column].tolist()):
            if is_empty(value):
                continue
            if ctype in DIRECT_KINDS:
                findings.append(CellFinding(row, column, ctype, 0, len(value), value, "column"))
            else:
                for f in find_in_text(value, names):
                    findings.append(CellFinding(row, column, f.kind, f.start, f.end, f.text, "text"))
    return column_types, findings


def validate_table(df, column_types, today=None):
    today = today or date.today()
    df = df.fillna("").astype(str).reset_index(drop=True)
    issues = []

    def flag(row, column, value, problem):
        issues.append({"row": row + 1, "column": column, "value": value, "problem": problem})

    first_of_type = {}
    for column, ctype in column_types.items():
        first_of_type.setdefault(ctype, column)

    for column, ctype in column_types.items():
        for row, value in enumerate(df[column]):
            v = value.strip()
            if is_empty(v):
                continue
            if ctype == "phone" and not PHONE_RE.fullmatch(v):
                flag(row, column, value, "phone number format not recognised")
            elif ctype == "email" and not EMAIL_RE.fullmatch(v):
                flag(row, column, value, "email address looks invalid")
            elif ctype == "iin" and not iin_is_valid(v):
                flag(row, column, value, "IIN has wrong length or check digit")
            elif ctype == "birth_date":
                born = parse_date(v)
                if born is None:
                    flag(row, column, value, "date could not be read")
                    continue
                age = age_on(born, today)
                if age < 14 or age > 80:
                    flag(row, column, value, f"age {age} looks wrong")
                elif age < 18:
                    flag(row, column, value, f"age {age}: parental consent needed")

    iin_col, birth_col = first_of_type.get("iin"), first_of_type.get("birth_date")
    if iin_col and birth_col:
        for row in range(len(df)):
            iin = df.at[row, iin_col].strip()
            born = parse_date(df.at[row, birth_col])
            if iin_is_valid(iin) and born and iin[:6] != born.strftime("%y%m%d"):
                flag(row, iin_col, iin, "IIN does not match birth date")
    if iin_col:
        counts = Counter(v.strip() for v in df[iin_col] if not is_empty(v))
        for row, v in enumerate(df[iin_col]):
            if counts.get(v.strip(), 0) > 1:
                flag(row, iin_col, v, "same IIN appears in more than one form")

    return pd.DataFrame(issues, columns=["row", "column", "value", "problem"])
