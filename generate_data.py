"""Generates fictional volunteer forms and an answer key.

Every name, number and address is made up. data/ground_truth.json lists each
piece of personal data and its exact position, so the detector can be measured.
"""
import csv
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

from vds.detectors import age_on, iin_check_digit, iin_is_valid

SEED = 7
N_FORMS = 40
TODAY = date(2026, 11, 1)
OUT = Path("data")
DIGITS = "0123456789"

FIRST_F = ["Аяулым", "Айгерим", "Аружан", "Асель", "Алина", "Дана", "Дильназ",
           "Жанель", "Камила", "Мадина", "Томирис", "Мария"]
FIRST_M = ["Арман", "Ерлан", "Данияр", "Алихан", "Темирлан", "Ерасыл", "Санжар",
           "Айдос", "Максат", "Руслан", "Дмитрий"]
SURNAMES = ["Ахметов", "Сейткалиев", "Жумабаев", "Касымов", "Нурланов", "Омаров",
            "Бекенов", "Тулегенов", "Искаков", "Садыков", "Ким", "Петров"]
# Гаухар and Серик are left out of the detector's name list on purpose.
MOTHERS = ["Сауле", "Гульнара", "Жанар", "Динара", "Гаухар", "Елена"]
FATHERS = ["Нурлан", "Марат", "Асхат", "Бауыржан", "Серик"]

CITIES = ["Алматы", "Алматы", "Алматы", "Астана", "Шымкент", "Конаев"]
STREETS = ["ул. Абая", "ул. Толе би", "ул. Сатпаева", "ул. Жандосова", "пр. Аль-Фараби",
           "ул. Розыбакиева", "мкр. Аксай-4", "мкр Самал-2", "ул. Байзакова"]
LANGUAGES = ["казахский, русский", "русский, английский", "казахский, русский, английский",
             "русский", "казахский, английский"]
AVAILABILITY = ["Пт вечер, Сб", "Сб, Вс", "только Вс", "Пт, Сб, Вс", "будни после 18:00"]
SIZES = ["XS", "S", "M", "L", "XL"]
HEALTH = ["", "", "", "", "нет", "нет", "астма", "аллергия на орехи",
          "сахарный диабет 1 типа", "не может долго стоять", "носит линзы"]
OPERATORS = ["701", "702", "705", "707", "747", "771", "775", "776", "777", "778"]
DOMAINS = ["gmail.com", "mail.ru", "mail.kz", "inbox.ru"]
PHONE_STYLES = ["plus_spaces", "eight_brackets", "compact", "plus_compact", "dashes"]

OPENINGS = [
    "Хочу получить опыт работы на больших мероприятиях.",
    "Люблю музыку и хочу помогать людям.",
    "В школе был опыт организации фестиваля, хочу продолжить.",
    "Хочу улучшить английский и познакомиться с новыми людьми.",
    "Интересно увидеть, как устроен концерт изнутри.",
    "Волонтёрство помогает мне стать увереннее.",
]
EXTRA_KINDS = ["phone", "email", "social", "birth", "address", "friend",
               "email_hidden", "phone_dots", "event_date", "order_number"]

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
    "я": "ya", "ә": "a", "ғ": "g", "қ": "q", "ң": "n", "ө": "o", "ұ": "u", "ү": "u",
    "һ": "h", "і": "i",
}


def translit(text):
    return "".join(TRANSLIT.get(ch, ch) for ch in text.lower())


def female_form(surname):
    return surname + "а" if surname.endswith(("ов", "ев", "ин")) else surname


def phone_digits(rng):
    return rng.choice(OPERATORS) + "".join(rng.choice(DIGITS) for _ in range(7))


def fmt_phone(d, style):
    a, b, c, e = d[:3], d[3:6], d[6:8], d[8:]
    return {
        "plus_spaces": f"+7 {a} {b} {c} {e}",
        "eight_brackets": f"8 ({a}) {b}-{c}-{e}",
        "compact": f"8{d}",
        "plus_compact": f"+7{d}",
        "dashes": f"8-{a}-{b}-{c}-{e}",
    }[style]


def make_iin(rng, born, female):
    if born.year < 2000:
        sex_digit = 4 if female else 3
    else:
        sex_digit = 6 if female else 5
    while True:
        body = born.strftime("%y%m%d") + str(sex_digit) + "".join(rng.choice(DIGITS) for _ in range(4))
        check = iin_check_digit(body)
        if check is not None:
            return body + str(check)


def fake_number(rng):
    while True:
        n = "".join(rng.choice(DIGITS) for _ in range(12))
        if not iin_is_valid(n):
            return n


def compose(parts):
    """Joins text parts and remembers where each piece of personal data ended up."""
    text, spans = "", []
    for part in parts:
        if isinstance(part, tuple):
            kind, value = part
            spans.append({"kind": kind, "start": len(text), "end": len(text) + len(value), "value": value})
            text += value
        else:
            text += part
    return text, spans


def make_person(rng):
    female = rng.random() < 0.6
    first = rng.choice(FIRST_F if female else FIRST_M)
    surname = rng.choice(SURNAMES)
    born = date(1996, 1, 1) + timedelta(days=rng.randint(0, 5300))
    user = translit(first) + rng.choice(["", ".", "_"]) + translit(surname)[:4]
    user += rng.choice(["", str(born.year % 100), str(rng.randint(1, 99))])
    return {
        "female": female,
        "first": first,
        "surname": surname,
        "surname_form": female_form(surname) if female else surname,
        "born": born,
        "age": age_on(born, TODAY),
        "phone_digits": phone_digits(rng),
        "email": f"{user}@{rng.choice(DOMAINS)}",
        "handle": "@" + translit(first) + rng.choice(["_vol", "_kz", ".art", str(born.year)]),
        "iin": make_iin(rng, born, female),
    }


def extra(kind, rng, p):
    if kind == "phone":
        return [" Лучше звонить на ", ("phone", fmt_phone(p["phone_digits"], rng.choice(PHONE_STYLES))), "."]
    if kind == "email":
        return [" Резюме могу отправить с ", ("email", p["email"]), "."]
    if kind == "social":
        return [" Мой инстаграм ", ("social", p["handle"]), "."]
    if kind == "birth":
        verb = "родилась" if p["female"] else "родился"
        return [f" Мне {p['age']}, {verb} ", ("birth_date", p["born"].strftime("%d.%m.%Y")), "."]
    if kind == "address":
        return [" Живу на ", ("address", f"{rng.choice(STREETS)} {rng.randint(1, 180)}"), ", могу приходить пешком."]
    if kind == "friend":
        friend_female = rng.random() < 0.5
        first = rng.choice(FIRST_F if friend_female else FIRST_M)
        surname = rng.choice(SURNAMES)
        if friend_female:
            surname = female_form(surname)
        word = "подруга" if friend_female else "друг"
        return [f" Со мной хочет пойти {word} ", ("name", f"{first} {surname}"), "."]
    if kind == "email_hidden":
        user, domain = p["email"].split("@")
        return [" Почта: ", ("email", f"{user} собака {domain}"), "."]
    if kind == "phone_dots":
        d = p["phone_digits"]
        return [" Мой номер ", ("phone", f"8.{d[:3]}.{d[3:6]}.{d[6:8]}.{d[8:]}"), "."]
    if kind == "event_date":
        verb = "записала" if p["female"] else "записал"
        return [f" Дату концерта 20.06.2027 уже {verb} в календарь."]
    if kind == "order_number":
        return [f" Номер заявки на сайте {fake_number(rng)}."]
    raise ValueError(kind)


def motivation(rng, p):
    parts = [rng.choice(OPENINGS)]
    for kind in rng.sample(EXTRA_KINDS, k=rng.choice([0, 1, 1, 2, 2, 3])):
        parts += extra(kind, rng, p)
    return compose(parts)


def emergency(rng, p):
    if rng.random() < 0.6:
        relative, first, surname = "мама", rng.choice(MOTHERS), female_form(p["surname"])
    else:
        relative, first, surname = "папа", rng.choice(FATHERS), p["surname"]
    phone = fmt_phone(phone_digits(rng), rng.choice(PHONE_STYLES))
    return compose([("name", f"{first} {surname}"), f" ({relative}), ", ("phone", phone)])


def main():
    rng = random.Random(SEED)
    rows, text_spans = [], []

    for i in range(N_FORMS):
        p = make_person(rng)
        city = rng.choice(CITIES)
        contact_text, contact_spans = emergency(rng, p)
        motivation_text, motivation_spans = motivation(rng, p)
        rows.append({
            "form_id": f"F-{1001 + i}",
            "full_name": f"{p['surname_form']} {p['first']}",
            "gender": "Ж" if p["female"] else "М",
            "birth_date": p["born"].strftime(rng.choice(["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"])),
            "iin": p["iin"],
            "phone": fmt_phone(p["phone_digits"], rng.choice(PHONE_STYLES)),
            "email": p["email"],
            "city": city,
            "address": f"г. {city}, {rng.choice(STREETS)}, д. {rng.randint(1, 180)}, кв. {rng.randint(1, 120)}",
            "languages": rng.choice(LANGUAGES),
            "availability": rng.choice(AVAILABILITY),
            "t_shirt_size": rng.choice(SIZES),
            "experience_years": str(rng.choice([0, 0, 1, 1, 2, 3, 4])),
            "emergency_contact": contact_text,
            "health_notes": rng.choice(HEALTH),
            "motivation": motivation_text,
        })
        text_spans.append({"emergency_contact": contact_spans, "motivation": motivation_spans})

    # Mistakes that real forms contain
    rows[4]["email"] = rows[4]["email"].replace("@", "")
    rows[10]["iin"] = rows[10]["iin"][:-1] + str((int(rows[10]["iin"][-1]) + 1) % 10)
    rows[16]["phone"] = rows[16]["phone"][:-1]
    rows[22]["birth_date"] = "2015-03-10"
    d = re.sub(r"\D", "", rows[28]["phone"])[-10:]
    rows[28]["phone"] = f"8.{d[:3]}.{d[3:6]}.{d[6:8]}.{d[8:]}"

    # Someone submitted the form twice
    duplicate = dict(rows[6])
    duplicate["form_id"] = f"F-{1001 + N_FORMS}"
    duplicate["availability"] = "Сб, Вс"
    rows.append(duplicate)
    text_spans.append(text_spans[6])

    column_kinds = {"full_name": "name", "birth_date": "birth_date", "iin": "iin", "phone": "phone",
                    "email": "email", "address": "address", "health_notes": "health"}
    truth = []
    for r, (row, spans) in enumerate(zip(rows, text_spans)):
        for column, kind in column_kinds.items():
            value = row[column]
            if value.strip().lower() not in ("", "нет"):
                truth.append({"row": r, "column": column, "kind": kind, "start": 0,
                              "end": len(value), "value": value, "location": "column"})
        for column, items in spans.items():
            for s in items:
                truth.append({"row": r, "column": column, **s, "location": "text"})

    OUT.mkdir(exist_ok=True)
    with open(OUT / "volunteers.csv", "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "ground_truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} forms, {len(truth)} personal data items in the answer key")


if __name__ == "__main__":
    main()
