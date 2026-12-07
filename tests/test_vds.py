from datetime import date

from vds.anonymize import age_band, mask_email, mask_phone, pseudonym
from vds.detectors import find_in_text, iin_check_digit, iin_is_valid
from vds.scanner import classify_column


def kinds(text, names=frozenset()):
    return [f.kind for f in find_in_text(text, names)]


def make_iin(prefix="0604036"):
    for serial in range(10000):
        body = f"{prefix}{serial:04d}"
        check = iin_check_digit(body)
        if check is not None:
            return body + str(check)


def test_phone_formats():
    for phone in ["+7 701 234 56 78", "8 (701) 234-56-78", "87012345678",
                  "+77012345678", "8-701-234-56-78"]:
        assert kinds(f"звоните {phone} вечером") == ["phone"], phone


def test_iin_check_digit():
    iin = make_iin()
    assert iin_is_valid(iin)
    assert not iin_is_valid(iin[:-1] + str((int(iin[-1]) + 1) % 10))
    assert kinds(f"ИИН {iin}") == ["iin"]


def test_order_number_is_not_iin():
    assert kinds("номер заявки 123456789012") == []


def test_birth_date_needs_context():
    assert kinds("родилась 03.04.2007") == ["birth_date"]
    assert kinds("концерт 20.06.2027") == []
    # a date in the next sentence is not a birth date
    assert kinds("родилась 03.04.2007. Дату концерта 20.06.2027 записала.") == ["birth_date"]
    assert kinds("родилась [BIRTH_DATE]. Дату концерта 20.06.2027 записала.") == []
    assert kinds("д.р. 03.04.2007") == ["birth_date"]


def test_email_and_social():
    assert sorted(kinds("пишите на aya.n@mail.ru или в инстаграм @aya_vol")) == ["email", "social"]


def test_address():
    assert kinds("живу на ул. Абая 45, кв. 3") == ["address"]


def test_names_are_merged():
    found = find_in_text("со мной пойдёт Дана Касымова", frozenset({"касымова"}))
    assert [(f.kind, f.text) for f in found] == [("name", "Дана Касымова")]


def test_unknown_first_name_next_to_known_surname():
    # Гаухар is not in the name list, but the surname is, so the whole name is masked
    found = find_in_text("Гаухар Ахметова (мама), +7 701 234 56 78", frozenset({"ахметова"}))
    assert [(f.kind, f.text) for f in found] == [("name", "Гаухар Ахметова"), ("phone", "+7 701 234 56 78")]


def test_obfuscated_email_is_missed():
    # Known limitation, described in the README
    assert kinds("почта aya собака mail.ru") == []


def test_masking():
    assert mask_phone("8 (701) 234-56-78") == "+7 701 *** ** 78"
    assert mask_email("aya.n@mail.ru") == "a***@mail.ru"


def test_pseudonym_is_stable_and_keyed():
    assert pseudonym("ахметова аяулым", b"k1") == pseudonym("ахметова аяулым", b"k1")
    assert pseudonym("ахметова аяулым", b"k1") != pseudonym("ахметова аяулым", b"k2")


def test_age_band():
    assert age_band("03.04.2007", date(2026, 11, 1)) == "18-20"
    assert age_band("not a date", date(2026, 11, 1)) == "unknown"


def test_column_detected_by_content():
    assert classify_column("contact", ["+7 701 111 22 33", "87021234567"]) == "phone"
