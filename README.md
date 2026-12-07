# VolunteerData Safe

A small tool that checks volunteer application forms for personal data and
makes a copy that contains only what a specific task needs.

## Why I built this

Volunteer centers collect a lot of personal data through application forms:
full names, phone numbers, IIN, home addresses, birth dates, and sometimes
health information. Most of it is needed only once, to contact or verify a
person. But the whole spreadsheet often gets forwarded to everyone involved
in an event, even when a task needs only a few columns, like availability or
T-shirt size. Personal data also shows up in places nobody checks, such as a
phone number or Instagram handle inside a motivation answer. Many volunteers
are school students, so a leak affects people who have little control over
where their data goes.

This project tries to solve that with one rule: share only what the task
needs. The tool finds personal data in the forms, removes the columns that
the chosen task doesn't need, masks what remains, and measures how much
personal data is still readable in the result.

## What it does

- Reads a CSV export of application forms (UTF-8 or Windows-1251, comma or semicolon).
- Finds personal data in two ways: by column (a column named "phone", or one
  that is mostly phone numbers) and inside free text, where people often write
  their phone number, Instagram handle or home address.
- Uses checks specific to Kazakhstan: the IIN is validated with its check digit
  and compared with the birth date, phone numbers follow +7 / 8 formats, and
  free text can be in Russian or Kazakh.
- Removes everything the chosen task does not need (data minimisation). Three
  purposes are built in: shift scheduling, uniform pickup and a blind
  interview shortlist.
- Masks what stays: `+7 701 *** ** 78`, `a***@mail.ru`, `[PHONE]` inside text.
- Replaces identity with a `volunteer_id`, so duplicate forms can still be
  matched without showing names. The web page uses random IDs that exist only
  while the page is open; the Python version uses HMAC-SHA256 with a secret key.
- Gives each form a risk score from simple rules and checks k-anonymity of the
  shared file.
- Flags data quality problems: invalid IIN, broken phone numbers, duplicate
  submissions, and volunteers under 18 who need parental consent.

## How I tested it

I could not use real volunteer data, so `generate_data.py` creates 41
fictional forms. It also writes an answer key with the exact position of
every piece of personal data. Some forms contain things I expected the tool
to miss, like an email written as "aya собака mail.ru".

`evaluate.py` compares the detector with the answer key and reports
precision and recall, separately for data in its own column and data inside
free text. Then it anonymizes the file for each purpose and checks how many
answer-key items can still be read in the result. A name counts as readable
if even one part of it is left.

## Results

Full report: [results/report.md](results/report.md). All numbers below come from
`python evaluate.py` on the 41 fictional forms (392 personal data items).

**Detection**

| Where the data was | Precision | Recall |
|---|---:|---:|
| Own column | 100% (267 of 267) | 100% (267 of 267) |
| Inside free text | 100% (113 of 113) | 90% (113 of 125) |

**Personal data still readable after anonymization**

| Shared file | Items still readable | Smallest group (k) |
|---|---:|---:|
| Original CSV | 392 of 392 | - |
| Shift scheduling | 0 of 392 | 1 |
| Uniform pickup | 0 of 392 | 2 |
| Interview shortlist | 21 of 392 | 4 |

**What the numbers show**

- What surprised me most about the experiment was that even when the software reported "0 items detected" in a sanitized copy, the cover letters still contained readable phone numbers (formatted with dots) and email addresses (written as "name [at] mail.ru").
- It turns out that while it’s easy to remove explicit fields like full names or personal identification numbers, free-text sections and unique combinations of data points—such as age paired with city—pose a hidden risk. At the "Alliance" volunteer organization, we frequently collect application forms for large-scale events, so I know firsthand how easy it is to accidentally share sensitive data with the wrong people.
- This project taught me to look beyond a formal, "checkbox-style" approach to data sanitization; instead, it showed me the importance of verifying what actually remains readable and identifying where the system might fail.

**A mistake the first evaluation hid**

At first a finding counted as correct if it overlapped the right item at all.
With that rule, names inside text had 100% recall. When I checked the masked
text I saw that 9 of 45 parents' names in the emergency contact field were only
half masked, for example `Гаухар [NAME]`: the surname was known from the name
column, but the first name was not in the name list. I made the evaluation
stricter (a finding must cover the whole item) and the real recall was 80%
(36 of 45). Then I changed the detector so that a capitalised word right next to
a known name is treated as part of the name. Recall went to 100% (45 of 45) with
no new false alarms.

A second bug showed up when I ran the web page on 300 generated sets. In
"родилась 03.04.2007. Дату концерта 20.06.2027" the concert date was sometimes
marked as a birth date, because the word "родилась" (or the `[BIRTH_DATE]` label
left after masking) was within 30 characters of it. Now the birth word must be in
the same sentence as the date.

## Known limitations

- Names in free text are found only if one part of the name is in the name
  dictionary or in the name column. A name where no part is known is missed.
- The test forms were written by the same person who wrote the detector, so the
  results are probably better than they would be on real forms.
- Emails and phones written to avoid filters ("собака", dots between digits)
  are not detected.
- An address is sometimes only partly masked, for example when the street
  name has a lowercase second word.
- The risk score only counts what the detector finds. If something is missed,
  the score looks better than reality.
- Small groups (low k) are reported but not fixed automatically.

## Running it

The tool is one web page, `index.html`. It works offline and needs nothing
installed:

1. Double-click `index.html` to open it in a browser.
2. Click **Generate fictional forms** (40 new made-up forms each time), or upload
   your own CSV.
3. Choose who will receive the copy, check the result, and click **Download copy**.

![Overview](docs/overview.png)

![Safe copy for the interview shortlist](docs/safe_copy.png)

The Python package `vds/` has the same rules and is used for testing and evaluation.
`generate_data.py` always makes the same 41 forms, so the results above can be repeated:

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python generate_data.py          # writes data/volunteers.csv and data/ground_truth.json
python evaluate.py               # writes results/report.md
python -m pytest
```

## Project structure

```
index.html          the web page (form generator, detection, masking, risk, export)
generate_data.py    fictional forms + answer key
evaluate.py         precision, recall, leak check -> results/report.md
vds/detectors.py    patterns, IIN check digit, name search
vds/scanner.py      column types, scanning, data quality checks
vds/anonymize.py    purpose profiles, masking, pseudonymous IDs
vds/risk.py         risk rules, k-anonymity
tests/              unit tests
data/               fictional forms and the answer key
results/            evaluation report
docs/               screenshots
```

## Data and privacy

The web page has no server. The CSV is read and processed inside the browser,
so nothing is uploaded. All data in this repository is fictional.

The idea of keeping only the data needed for a purpose comes from data
minimisation in the GDPR and from Kazakhstan's law on personal data and their
protection.

## Next steps

- Compare the name dictionary with a named-entity recognition model for Russian.
- Automatically generalise rare combinations until every group has k >= 3.
- With the center's permission, run the tool locally on real forms and publish
  only aggregate counts.
