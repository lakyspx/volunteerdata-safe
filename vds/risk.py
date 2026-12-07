"""Simple, explainable risk rules and a k-anonymity check."""
from collections import defaultdict

import pandas as pd

# Points for each type of personal data present in a form (counted once per type).
WEIGHTS = {
    "iin": 5,         # unique national ID, also reveals birth date and sex
    "health": 4,      # special category of data
    "phone": 3,
    "address": 3,
    "email": 2,
    "birth_date": 2,
    "social": 2,
    "name": 2,
}
HIDDEN_IN_TEXT = 2   # extra points: data inside free text is easy to forward by accident
LEVELS = ((10, "High"), (4, "Medium"), (0, "Low"))
QUASI_IDENTIFIERS = ("age_band", "city", "gender")


def row_risk(findings, n_rows, column_types):
    kinds = defaultdict(set)
    in_free_text = set()
    for f in findings:
        kinds[f.row].add(f.kind)
        if column_types.get(f.column) == "free_text":
            in_free_text.add(f.row)

    rows = []
    for row in range(n_rows):
        score = sum(WEIGHTS.get(k, 1) for k in kinds[row])
        if row in in_free_text:
            score += HIDDEN_IN_TEXT
        level = next(label for limit, label in LEVELS if score >= limit)
        rows.append({"row": row + 1, "score": score, "level": level,
                     "found": ", ".join(sorted(kinds[row]))})
    return pd.DataFrame(rows)


def k_anonymity(df, columns=QUASI_IDENTIFIERS):
    """For each row: how many rows share its combination of quasi-identifiers."""
    cols = [c for c in columns if c in df.columns]
    if not cols:
        return None, []
    return df.groupby(cols)[cols[0]].transform("count"), cols
