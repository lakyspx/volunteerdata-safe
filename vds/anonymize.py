"""Keeps only what a task needs, masks the rest, adds pseudonymous IDs."""
import hashlib
import hmac
import secrets
from collections import defaultdict
from datetime import date

import pandas as pd

from .detectors import age_on, parse_date
from .scanner import is_empty

PROFILES = {
    "Shift scheduling": {
        "about": "The coordinator plans shifts. Needs availability, languages and "
                 "experience. Does not need phone numbers, IIN or addresses.",
        "keep": ["city", "languages", "availability", "experience_years"],
        "age_band": True,
    },
    "Uniform pickup": {
        "about": "Staff hand out T-shirts. Needs only the size and the city.",
        "keep": ["city", "t_shirt_size"],
        "age_band": False,
    },
    "Interview shortlist": {
        "about": "Reviewers read motivation answers without seeing names or contacts, "
                 "so they judge the answer and not the person.",
        "keep": ["languages", "experience_years", "motivation"],
        "age_band": True,
    },
}

AGE_BANDS = ((0, 17, "under 18"), (18, 20, "18-20"), (21, 24, "21-24"),
             (25, 34, "25-34"), (35, 120, "35+"))


def pseudonym(source, key):
    digest = hmac.new(key, source.encode("utf-8"), hashlib.sha256).hexdigest()
    return "V-" + digest[:6].upper()


def age_band(value, today):
    born = parse_date(value)
    if born is None:
        return "unknown"
    age = age_on(born, today)
    for low, high, label in AGE_BANDS:
        if low <= age <= high:
            return label
    return "unknown"


def mask_phone(value):
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) < 10:
        return "[PHONE]"
    d = digits[-10:]
    return f"+7 {d[:3]} *** ** {d[-2:]}"


def mask_email(value):
    user, at, domain = value.strip().partition("@")
    if not at or not user:
        return "[EMAIL]"
    return f"{user[0]}***@{domain}"


def initials(name):
    return " ".join(part[0] + "." for part in name.split())


def mask_spans(text, cell_findings):
    for f in sorted(cell_findings, key=lambda f: f.start, reverse=True):
        text = text[:f.start] + f"[{f.kind.upper()}]" + text[f.end:]
    return text


def transform(value, ctype, cell_findings):
    if is_empty(value):
        return value
    if ctype == "name":
        return initials(value)
    if ctype == "phone":
        return mask_phone(value)
    if ctype == "email":
        return mask_email(value)
    if ctype == "iin":
        return "[IIN]"
    if ctype == "birth_date":
        return "[BIRTH_DATE]"
    if ctype == "address":
        return "[ADDRESS]"
    if ctype == "health":
        return value  # only kept when the user chose it on purpose; the app warns
    return mask_spans(value, cell_findings)


def anonymize(df, column_types, findings, keep, add_age_band=True, key=None, today=None):
    df = df.fillna("").astype(str).reset_index(drop=True)
    key = key or secrets.token_bytes(16)
    today = today or date.today()

    id_columns = [c for c, t in column_types.items() if t in ("name", "iin")]
    out = pd.DataFrame(index=df.index)
    out["volunteer_id"] = [
        pseudonym("|".join(df.at[i, c].strip().lower() for c in id_columns) or f"row-{i}", key)
        for i in df.index
    ]

    birth_columns = [c for c, t in column_types.items() if t == "birth_date"]
    if add_age_band and birth_columns:
        out["age_band"] = [age_band(v, today) for v in df[birth_columns[0]]]

    by_cell = defaultdict(list)
    for f in findings:
        by_cell[(f.row, f.column)].append(f)

    for column in keep:
        if column not in df.columns:
            continue
        ctype = column_types.get(column, "other")
        out[column] = [transform(df.at[i, column], ctype, by_cell[(i, column)]) for i in df.index]
    return out
