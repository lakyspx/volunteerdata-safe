# VolunteerData Safe: Project Guide

This guide explains the whole project: what it does, how every part works, what the
results mean, and what is left to do before submission. It is written so that it can be
given to an AI assistant (ChatGPT or similar) as context, together with the code files,
so that any question about the project can be asked and answered.

---

## 1. The project in one paragraph

Volunteer centers collect application forms with a lot of personal data: full names,
phone numbers, IIN, home addresses, birth dates, health notes. Usually the whole
spreadsheet is forwarded to everyone involved in an event, even when a task needs only a
few columns. VolunteerData Safe takes a CSV of forms, finds the personal data (both in
whole columns and hidden inside free-text answers), keeps only the columns a chosen task
needs, masks what is left, scores the risk of each form, checks data quality, and exports
a safer copy. An experiment measures how much personal data the tool finds and how much
is still readable after anonymization. All data is fictional.

Background: Ayaulym is deputy coordinator for analytics at the volunteer center
"Alliance" and reviews candidate application forms, so the problem comes from her real
work.

---

## 2. Status: is it ready?

**Ready to submit as a portfolio project: yes.** It runs, it is tested (13 unit tests),
it has a measured experiment with honest results, documented bugs and limitations.

**Ready for real volunteer data in production: no.** Reasons:

| Problem | Why it matters |
|---|---|
| Recall inside free text is 90%, not 100% | Phones written with dots (`8.707.786.57.97`) and emails written as `name собака mail.ru` are missed and leak |
| Tested only on generated forms | The same person wrote the generator and the detector, so real forms will likely score lower |
| "0 items detected" after anonymization can be wrong | The tool cannot see what it missed; a user might trust the number |
| k-anonymity is reported but not fixed | In the shift-scheduling copy some volunteers are unique by age group + city (k = 1) |
| Interface only in English | Real coordinators would want Russian or Kazakh |
| Two implementations (Python and JavaScript) | They can drift apart if one is changed and the other is not |

Honest way to describe it: a helper that does the first pass, after which a person
checks the copy before sending.

---

## 3. How to run it

**Web page (main tool, no installation):**
1. Open the `volunteerdata-safe` folder and double-click `index.html`.
2. Click **Generate fictional forms** (40 new made-up forms each click), or upload a CSV.
3. Choose who receives the copy (Shift scheduling, Uniform pickup, Interview shortlist).
4. Check the tabs and click **Download copy (CSV)**.

**Python (tests and experiment):**
```
cd ~/Desktop/volunteerdata-safe
source .venv/bin/activate
pip install -r requirements.txt
python generate_data.py     # 41 fixed fictional forms + answer key in data/
python evaluate.py          # experiment, saves results/report.md
python -m pytest            # 13 tests, should all pass
```

---

## 4. Files

```
index.html          The web page. Contains the generator, detection, masking, risk,
                    k-anonymity and export, all in JavaScript. Works offline.
generate_data.py    Makes 41 fictional forms (data/volunteers.csv) and an answer key
                    (data/ground_truth.json) with the exact position of every piece of
                    personal data. Fixed random seed, so it is the same every time.
evaluate.py         The experiment: compares the detector with the answer key, then
                    anonymizes for each purpose and counts what is still readable.
vds/detectors.py    Regular expressions, IIN check digit, birth-date context, name search.
vds/scanner.py      Reads the CSV, decides what each column is, scans cells, data quality.
vds/anonymize.py    Purpose profiles, masking, age groups, pseudonymous volunteer_id.
vds/risk.py         Risk score per form, k-anonymity.
tests/test_vds.py   13 unit tests.
data/               The fictional forms and the answer key.
results/report.md   Full output of the experiment.
docs/               Screenshots for the README.
README.md           English description for GitHub and admissions.
```

The Python package `vds/` and the JavaScript in `index.html` implement the same rules.
On the sample file both find exactly the same 380 items at the same positions.

---

## 5. How it works, step by step

### Step 1. Read the CSV
`scanner.load_csv` (Python) / `parseCSV` (JS). Tries UTF-8 first, then Windows-1251
(common for Excel in Kazakhstan and Russia). Detects whether the separator is a comma or
a semicolon by counting them in the first line.

### Step 2. Decide what each column is
`classify_column`. Two ways:
1. **By header name.** The header is compared with hints in a fixed order: `iin/иин`,
   `email/почта`, `phone/телефон`, `birth/рожд`, `address/адрес`, `health/медицин`,
   `emergency/экстрен`, `name/фио/имя`. The order matters: `email_address` must become
   email, not address.
2. **By content**, if the header gives no hint. If the average value is longer than 40
   characters, the column is free text. If at least 60% of values are full emails, full
   phone numbers, or valid IINs, the column gets that type.

Types: `name, phone, email, iin, birth_date, address, health` are "direct" personal data
(the whole cell is personal). `free_text` and `contact_text` are scanned inside.
Everything else is `other`.

### Step 3. Find personal data inside text
`detectors.find_in_text`. Runs several detectors on each text cell:

| Kind | How it is found |
|---|---|
| email | Regex `name@domain.tld` |
| social | Regex `@handle`, not part of an email |
| phone | Regex for Kazakhstan numbers: `+7` or `8`, then a code starting with 7, then 7 digits, with optional spaces, dashes, brackets |
| iin | Any 12-digit number, **kept only if the check digit is valid** (see below). This is why an order number like `123456789012` is not flagged |
| birth_date | A date, **kept only if a birth word** (`родил`, `рожд`, `д.р`, `born`, `birth`, `туған`) is within 30 characters before it **and in the same sentence** |
| address | Regex starting with `ул.`, `улица`, `пр.`, `проспект`, `мкр`, `микрорайон`, then a name, house number, apartment |
| name | Capitalised words found in a name list (common Kazakh/Russian first names + every word from the name column). A capitalised word right next to a known name is taken as part of the name |

If two findings overlap, the longer one is kept (`_remove_overlaps`).

**IIN check digit.** An IIN has 12 digits: `YYMMDD` birth date, 1 digit for century and
sex, 4 serial digits, 1 check digit. The check digit is the sum of the first 11 digits
multiplied by weights 1..11, modulo 11. If the result is 10, use weights
3,4,5,6,7,8,9,10,11,1,2 instead. If it is 10 again, the number is invalid. The tool also
checks that the month is 1-12 and the day is 1-31.

### Step 4. Check data quality
`validate_table`. Flags: phone format not recognised, invalid email, IIN with wrong check
digit, unreadable birth date, age under 14 or over 80 ("looks wrong"), age under 18
("parental consent needed"), IIN that does not match the birth date, the same IIN in more
than one form (duplicate submission).

### Step 5. Score the risk of each form
`risk.row_risk`. Each type of personal data found in a form adds points once:
IIN 5, health 4, phone 3, address 3, email 2, birth date 2, social 2, name 2. Data found
inside free text adds 2 more, because it is easy to forward by accident.
10+ = High, 4-9 = Medium, below 4 = Low. In the sample every original form is High,
because every form has an IIN, phone and address.

### Step 6. Make the safe copy for a purpose (data minimisation)
`anonymize.anonymize`. Each purpose keeps only the columns it needs:

| Purpose | Keeps | Age group |
|---|---|---|
| Shift scheduling | city, languages, availability, experience_years | yes |
| Uniform pickup | city, t_shirt_size | no |
| Interview shortlist | languages, experience_years, motivation | yes |

The user can add or remove columns. Whatever is kept is masked:
- name -> initials (`А. Д.`)
- phone -> `+7 701 *** ** 78`
- email -> `a***@mail.ru`
- IIN, birth date, address -> `[IIN]`, `[BIRTH_DATE]`, `[ADDRESS]`
- text -> each finding replaced by its label, e.g. `[PHONE]`, `[NAME]`
- health is kept as is only if chosen on purpose, with a warning (special category)

**Age group** replaces the birth date: under 18, 18-20, 21-24, 25-34, 35+.

**volunteer_id** replaces identity, so duplicate forms still match without names:
- Python: HMAC-SHA256 of name + IIN with a secret key. Same person -> same ID; without
  the key nobody can recompute it.
- Web page: a random ID kept only in memory while the page is open. Can't be reversed.

### Step 7. Check k-anonymity
`risk.k_anonymity`. Even without names, a person can be recognised by a combination of
ordinary fields (quasi-identifiers). Here: age group, city, gender. For each row, k is
how many rows share the same combination. k = 1 means the person is unique and someone
who knows them can recognise them. The page warns when anyone is in a group smaller
than 3.

### Step 8. Scan the copy again and export
The copy is scanned again with the same detectors. If anything still looks like personal
data, it is listed with a warning. Then the CSV can be downloaded (UTF-8 with BOM so
Excel opens Cyrillic correctly).

---

## 6. The experiment

**Data.** `generate_data.py` makes 41 forms (40 + 1 duplicate) with a fixed seed. It
plants things on purpose: phones and emails inside motivation answers, a friend's name,
an address in text, a birth date in text, a concert date (should NOT be flagged), a
12-digit order number (should NOT be flagged), and hard cases expected to be missed
(phone with dots, email with "собака"). It also plants form errors: invalid email,
wrong IIN check digit, too-short phone, an 11-year-old, a dotted phone in the phone
column, a duplicate form. Parents' first names Гаухар and Серик are left out of the name
list on purpose. The answer key has 392 items with exact positions.

**Detection metrics.** `evaluate.match` compares findings with the answer key.
- **Precision** = correct findings / all findings (how many alarms were real).
- **Recall** = correct findings / all real items (how much was found).
- A finding counts as correct only if it covers the **whole** item. Partial finds count
  as missed, because the rest is still readable.

**Leak check.** For each purpose the file is anonymized, and every answer-key item is
searched for in the result. Phones and IINs are compared by digits; a name counts as
readable if even one part of it remains.

**Results** (from `results/report.md`):

| Where | Precision | Recall |
|---|---:|---:|
| Own column | 100% (267/267) | 100% (267/267) |
| Inside free text | 100% (113/113) | 90% (113/125) |

| Shared file | Still readable | Smallest group k |
|---|---:|---:|
| Original | 392 of 392 | - |
| Shift scheduling | 0 | 1 |
| Uniform pickup | 0 | 2 |
| Interview shortlist | 21 | 4 |

**What they mean:**
- Columns are easy; free text is hard. All 12 misses are planted hard cases: 7 dotted
  phones and 5 "собака" emails.
- Only the interview shortlist keeps free text, so only it leaks. 21 items = those 7
  phones and 5 emails; some numbers are counted more than once because the same number
  is also in the phone column of the answer key.
- Shift scheduling leaks no data but has k = 1: some volunteers are the only person of
  their age group in their city.
- After anonymization the tool shows "0 detected" even though 21 items are readable. The
  answer key is what reveals this.

**Bugs found by testing (good material for interviews and essays):**
1. *Half-masked names.* The first version counted any overlap as correct and showed 100%
   recall for names in text. Looking at the masked text showed 9 of 45 parents' names
   only half masked, e.g. `Гаухар [NAME]`. After making the evaluation strict, real
   recall was 80% (36/45). Fix: a capitalised word next to a known name is part of the
   name. Recall became 100% (45/45) with no new false alarms.
2. *Concert date flagged as birth date.* Running the web page on 300 generated sets showed
   that in "родилась 03.04.2007. Дату концерта 20.06.2027" the concert date was sometimes
   flagged, because "родилась" (or the `[BIRTH_DATE]` label after masking, which contains
   the word "birth") was within 30 characters. Fix: the birth word must be in the same
   sentence.

---

## 7. Known limitations

- Names are found only if at least one part is in the name list or the name column.
- Phones with dots and emails with "собака" are not detected.
- Addresses like "ул. Толе би 126" are only partly masked (lowercase second word "би").
- The risk score counts only what was detected.
- Low k is reported, not fixed automatically.
- Test data was written by the same person as the detector.

Ideas for next steps: compare the name list with a named-entity recognition model for
Russian; automatically generalise rare combinations until k >= 3; with the center's
permission, run the tool locally on real forms and publish only aggregate counts.

---

## 8. Key terms

| Term | Meaning |
|---|---|
| Personal data | Any information that identifies a person directly or indirectly |
| Data minimisation | Share only the data needed for a specific purpose (GDPR principle, also in Kazakhstan's law on personal data and their protection) |
| Masking | Replacing part or all of a value, e.g. `+7 701 *** ** 78` |
| Pseudonymisation | Replacing identity with an ID that can't be linked back without extra information (the key) |
| HMAC-SHA256 | A keyed hash: the same input and key always give the same output, but without the key the output can't be recomputed |
| Quasi-identifier | A field that is not identifying alone but can be in combination (age, city, gender) |
| k-anonymity | Every person shares their quasi-identifier combination with at least k-1 others |
| Precision / Recall | Share of alarms that are real / share of real items that were found |
| False positive / negative | Flagged but not personal / personal but not flagged |
| Regular expression | A text pattern used to find things like phone numbers |
| IIN | Kazakhstan's 12-digit individual identification number |

---

## 9. What Ayaulym should do before submitting

1. **Run everything herself** (section 3). Open the page, generate forms, try all three
   purposes, open every tab, download a copy, open it in Excel.
2. **Read the code with this guide open**, file by file, in this order: `detectors.py`,
   `scanner.py`, `anonymize.py`, `risk.py`, `evaluate.py`, `generate_data.py`, then the
   script in `index.html`. She should be able to explain every function in her own words.
3. **Change something small and see what happens**, for example add a name to
   `COMMON_FIRST_NAMES`, or change a risk weight, then rerun `evaluate.py` and the tests.
   This is the fastest way to really understand the code.
4. **Retake the two screenshots** in `docs/` from the current page (the files there show an
   older layout). On Mac: Cmd+Shift+4. Save over `docs/overview.png` and
   `docs/safe_copy.png`.
5. **Write her own reflection** in the README "What the numbers show" section or in an
   essay: what surprised her, what failed, what she would do differently, and how this
   connects to her work reviewing forms at "Alliance".
6. **Optional but strong:** ask a friend to write about 10 fictional forms by hand without
   seeing the code, run the tool on them, and report those results separately. This
   answers the criticism that the test data was made for the detector.
7. **Publish on GitHub:** create an empty repository `volunteerdata-safe`, then:
   ```
   cd ~/Desktop/volunteerdata-safe
   git init
   git add .
   git commit -m "VolunteerData Safe: detection, anonymization, evaluation"
   git branch -M main
   git remote add origin https://github.com/<username>/volunteerdata-safe.git
   git push -u origin main
   ```
   Then Settings -> Pages -> Deploy from branch -> `main`. The page will be live at
   `https://<username>.github.io/volunteerdata-safe/`. This guide is in `.gitignore`, so
   it stays on her computer and is not published.
8. **Prepare a 2-3 minute demo**: problem -> generate forms -> show hidden phone numbers in
   "What was found" -> choose a purpose -> show the safe copy and the k warning ->
   show the results table and the half-masked-names bug.

**Questions she should be ready to answer:**
- Why not just delete the personal columns? (Data hides inside free text.)
- How does the tool know a 12-digit number is an IIN and not an order number?
- Why is precision 100% but recall 90%? Which is more important here, and why?
- What is k-anonymity and why is k = 1 a problem even with no names?
- Why is the volunteer_id made with a secret key and not a plain hash of the name?
- How did you find the half-masked names bug? Why did the first evaluation miss it?
- Why are the results probably too optimistic, and how would you test it better?
- What would you need to change before using it on real forms at "Alliance"?

---

## 10. How to use this guide with ChatGPT

1. Start a new chat.
2. Upload this file (`PROJECT_GUIDE.md`) and the code files: `index.html`,
   `generate_data.py`, `evaluate.py`, everything in `vds/`, `tests/test_vds.py`,
   `results/report.md`, `README.md`.
3. Paste this first message:

   > I built this project for my university applications. The attached guide explains
   > it, and the code is attached too. Please answer my questions about the project
   > using these files. When you explain code, point to the exact file and function.
   > Explain simply; I am a high school student. If something in the guide and the code
   > disagree, tell me.

4. Example questions to ask:
   - "Walk me through what happens when I click Generate, line by line in index.html."
   - "Explain the IIN check digit with a real example number."
   - "Explain the regular expression for phone numbers piece by piece."
   - "Why does evaluate.py count a partial finding as missed?"
   - "Quiz me with 10 interview questions about this project and grade my answers."
   - "How could I make the detector find phone numbers written with dots, and what new
     false alarms might that cause?"
   - "Explain k-anonymity using my shift-scheduling results."
   - "Объясни на русском, как работает файл anonymize.py."

The goal is for her to understand and be able to explain every part herself, not only
to have the files.
