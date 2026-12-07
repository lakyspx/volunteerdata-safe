"""Measures the detector against the answer key and checks what leaks after anonymization.

Run generate_data.py first. The report is saved to results/report.md.
"""
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from vds.anonymize import PROFILES, anonymize
from vds.risk import k_anonymity
from vds.scanner import load_csv, scan_table

DATA = Path("data")
RESULTS = Path("results")
TODAY = date(2026, 11, 1)      # fixed so results don't change between runs
KEY = b"evaluation-key"
WHERE = {"column": "own column", "text": "inside text"}


def match(findings, truth):
    candidates = defaultdict(list)
    for j, t in enumerate(truth):
        candidates[(t["row"], t["column"], t["kind"])].append(j)

    # A finding counts as correct only if it covers the whole item.
    # If it covers only part (for example the surname but not the first name),
    # the item counts as missed, because the rest stays readable after masking.
    used, partial, false_alarms = set(), {}, []
    stats = defaultdict(Counter)
    for f in findings:
        hit, overlap = None, None
        for j in candidates[(f.row, f.column, f.kind)]:
            t = truth[j]
            if j in used or not (f.start < t["end"] and t["start"] < f.end):
                continue
            if f.start <= t["start"] and f.end >= t["end"]:
                hit = j
                break
            overlap = j
        if hit is not None:
            used.add(hit)
            partial.pop(hit, None)
            stats[(f.kind, truth[hit]["location"])]["tp"] += 1
        elif overlap is not None:
            partial.setdefault(overlap, []).append(f.text)
        else:
            stats[(f.kind, f.location)]["fp"] += 1
            false_alarms.append(f)

    missed = [t for j, t in enumerate(truth) if j not in used]
    for t in missed:
        stats[(t["kind"], t["location"])]["fn"] += 1
    partly_found = [(truth[j], texts) for j, texts in partial.items() if j not in used]
    return stats, false_alarms, missed, partly_found


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "n/a"


def line(kind, where, s):
    tp, fp, fn = s["tp"], s["fp"], s["fn"]
    return f"| {kind} | {WHERE.get(where, where)} | {tp} | {fp} | {fn} | {pct(tp, tp + fp)} | {pct(tp, tp + fn)} |"


def stats_table(stats):
    rows = ["| Type | Where | Correct | False alarms | Missed | Precision | Recall |",
            "|---|---|---:|---:|---:|---:|---:|"]
    totals = defaultdict(Counter)
    for (kind, where), s in sorted(stats.items()):
        rows.append(line(kind, where, s))
        totals[where].update(s)
    for where, s in sorted(totals.items()):
        rows.append(line("**all**", where, s))
    return rows


def still_readable(kind, value, row_text, row_digits):
    if kind in ("phone", "iin"):
        needle = re.sub(r"\D", "", value)[-10:]
        return len(needle) >= 7 and needle in row_digits
    if kind == "name":
        # strict: even one surname left in the text counts as readable
        tokens = [t for t in value.lower().split() if len(t) >= 3]
        return any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", row_text) for t in tokens)
    needle = value.strip().lower()
    return len(needle) >= 3 and needle in row_text


def readable_items(table, truth):
    texts = [" | ".join(map(str, r)).lower() for r in table.itertuples(index=False)]
    digits = [re.sub(r"\D", "", t) for t in texts]
    return [t for t in truth if still_readable(t["kind"], t["value"], texts[t["row"]], digits[t["row"]])]


def main():
    df = load_csv((DATA / "volunteers.csv").read_bytes())
    truth = json.loads((DATA / "ground_truth.json").read_text(encoding="utf-8"))
    column_types, findings = scan_table(df)
    stats, false_alarms, missed, partly_found = match(findings, truth)
    partly_ids = {id(t) for t, _ in partly_found}

    lines = ["# Evaluation results", "",
             f"Forms: {len(df)}. Personal data items in the answer key: {len(truth)}.", "",
             "## 1. Detection", "", *stats_table(stats), "",
             "## 2. Personal data still readable in the shared file", "",
             "| File | Items still readable | Smallest group (k) |", "|---|---:|---:|",
             f"| Original CSV | {len(readable_items(df, truth))} of {len(truth)} | - |"]

    leaks = {}
    for name, profile in PROFILES.items():
        keep = [c for c in profile["keep"] if c in df.columns]
        out = anonymize(df, column_types, findings, keep, profile["age_band"], key=KEY, today=TODAY)
        left = readable_items(out, truth)
        sizes, _ = k_anonymity(out)
        k = int(sizes.min()) if sizes is not None else "-"
        lines.append(f"| {name} | {len(left)} of {len(truth)} | {k} |")
        leaks[name] = left

    not_found = [t for t in missed if id(t) not in partly_ids]
    lines += ["", "## 3. Missed items", ""]
    lines += [f"- form {t['row'] + 1}, {t['column']}, {t['kind']}: `{t['value']}`" for t in not_found] or ["- none"]
    lines += ["", "Found only in part (counted as missed):", ""]
    lines += [f"- form {t['row'] + 1}, {t['column']}, {t['kind']}: `{t['value']}`, found `{', '.join(texts)}`"
              for t, texts in partly_found] or ["- none"]
    lines += ["", "## 4. False alarms", ""]
    lines += [f"- form {f.row + 1}, {f.column}, {f.kind}: `{f.text}`" for f in false_alarms] or ["- none"]
    lines += ["", "## 5. What leaked into shared files", ""]
    for name, left in leaks.items():
        lines.append(f"**{name}**")
        lines += [f"- form {t['row'] + 1}, {t['kind']}: `{t['value']}`" for t in left] or ["- nothing"]
        lines.append("")

    RESULTS.mkdir(exist_ok=True)
    report = "\n".join(lines)
    (RESULTS / "report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
