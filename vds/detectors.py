"""Pattern-based detection of personal data.

Tuned for forms from Kazakhstan: +7/8 phone numbers, the 12-digit IIN
with its check digit, and free text in Russian, Kazakh or English.
"""
import re
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int
    text: str


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SOCIAL_RE = re.compile(r"(?<![\w.@])@[A-Za-z0-9_][A-Za-z0-9_.]{1,28}[A-Za-z0-9_]")
# All Kazakhstan area and mobile codes start with 7: +7 701..., 8 (727)...
PHONE_RE = re.compile(
    r"(?<![\d+])(?:\+7|8)[\s-]?\(?7\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"
)
IIN_RE = re.compile(r"(?<!\d)\d{12}(?!\d)")
DATE_RE = re.compile(
    r"(?<!\d)(?:\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}|(?:19|20)\d{2}-\d{2}-\d{2})(?!\d)"
)
ADDRESS_RE = re.compile(
    r"(?<!\w)(?i:ул\.|улица|пр\.|пр-т|проспект|мкр\.?|микрорайон)\s*"
    r"[А-ЯЁA-Z0-9][\w-]*(?:\s[А-ЯЁA-Z][\w-]*)?"
    r"(?:,?\s*(?i:д\.|дом)?\s*\d+[а-яa-z]?)?"
    r"(?:,?\s*(?i:кв\.|квартира)\s*\d+)?"
)
NAME_TOKEN_RE = re.compile(r"(?<!\w)[А-ЯЁӘҒҚҢӨҰҮҺІ][а-яёәғқңөұүһі]+(?!\w)")

# A date in free text counts as a birth date only if one of these is close before it.
# Otherwise "концерт 20.06.2027" would be flagged too.
BIRTH_WORDS = ("родил", "рожд", "д.р", "born", "birth", "туған")

COMMON_FIRST_NAMES = frozenset("""
даниэль аяулым айбар асель алина алия ажар дана дильназ динара жанар жанель
камила мадина сауле томирис гульнара мария анна елена арман ерлан данияр алихан
темирлан ерасыл санжар айдос максат руслан нурлан марат асхат бауыржан дмитрий иван
""".split())

DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y")

IIN_WEIGHTS_1 = tuple(range(1, 12))
IIN_WEIGHTS_2 = (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2)


def iin_check_digit(first11):
    """Check digit for the first 11 digits of an IIN, or None if no valid one exists."""
    digits = [int(c) for c in first11]
    check = sum(d * w for d, w in zip(digits, IIN_WEIGHTS_1)) % 11
    if check == 10:
        check = sum(d * w for d, w in zip(digits, IIN_WEIGHTS_2)) % 11
        if check == 10:
            return None
    return check


def iin_is_valid(value):
    value = str(value).strip()
    if len(value) != 12 or not value.isdigit():
        return False
    if iin_check_digit(value[:11]) != int(value[11]):
        return False
    month, day = int(value[2:4]), int(value[4:6])
    return 1 <= month <= 12 and 1 <= day <= 31 and value[6] in "0123456"


def parse_date(value):
    value = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def age_on(born, today):
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


SENTENCE_END_RE = re.compile(r"[.!?]\s+[А-ЯЁA-Z]")


def _near_birth_word(text, start):
    # The birth word must be in the same sentence as the date. Otherwise in
    # "родилась 03.04.2007. Дату концерта 20.06.2027" the concert date was flagged too.
    window = text[max(0, start - 30):start]
    sentence = SENTENCE_END_RE.split(window)[-1].lower()
    return any(word in sentence for word in BIRTH_WORDS)


def _find_names(text, names):
    tokens = list(NAME_TOKEN_RE.finditer(text))
    known = [t.group().lower() in names for t in tokens]

    def next_to(i, j):
        return 0 <= j < len(tokens) and text[tokens[min(i, j)].end():tokens[max(i, j)].start()] == " "

    # A capitalised word right next to a known name is taken as part of the name.
    # Without this "Гаухар Ахметова" became "Гаухар [NAME]" when only the surname was known.
    keep = [known[i] or (next_to(i, i - 1) and known[i - 1]) or (next_to(i, i + 1) and known[i + 1])
            for i in range(len(tokens))]

    spans = []
    for i, t in enumerate(tokens):
        if not keep[i]:
            continue
        # "Дана Касымова" should be one finding, not two
        if spans and text[spans[-1][1]:t.start()] == " ":
            spans[-1] = (spans[-1][0], t.end())
        else:
            spans.append((t.start(), t.end()))
    return [Finding("name", s, e, text[s:e]) for s, e in spans]


def _remove_overlaps(findings):
    kept = []
    for f in sorted(findings, key=lambda f: (f.start, -(f.end - f.start))):
        if kept and f.start < kept[-1].end:
            continue
        kept.append(f)
    return kept


def find_in_text(text, known_names=frozenset(), birth_needs_context=True):
    found = []

    def add(kind, m):
        found.append(Finding(kind, m.start(), m.end(), m.group()))

    for m in EMAIL_RE.finditer(text):
        add("email", m)
    for m in SOCIAL_RE.finditer(text):
        add("social", m)
    for m in PHONE_RE.finditer(text):
        add("phone", m)
    for m in IIN_RE.finditer(text):
        if iin_is_valid(m.group()):
            add("iin", m)
    for m in DATE_RE.finditer(text):
        if not birth_needs_context or _near_birth_word(text, m.start()):
            add("birth_date", m)
    for m in ADDRESS_RE.finditer(text):
        add("address", m)
    found.extend(_find_names(text, known_names | COMMON_FIRST_NAMES))
    return _remove_overlaps(found)
