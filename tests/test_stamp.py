from edb import yamlio
from edb.fingerprint import fingerprint
from edb.stamp import stamp
from edb.validate import validate

from conftest import TEXT_EN, write_repo


def test_stamp_adds_then_updates_based_on(tmp_path):
    write_repo(tmp_path, stamp=False)
    target = tmp_path / "i18n/fr/exercises/push-up.yaml"
    value = stamp(tmp_path, "fr", "push-up")
    assert value == fingerprint(TEXT_EN["push-up"])
    assert yamlio.read(target)["based_on"] == value
    target.write_text(target.read_text().replace(value, "deadbeef"))
    stamp(tmp_path, "fr", "push-up")
    text = target.read_text()
    assert text.count("based_on") == 1 and value in text


def test_stamp_quotes_digit_only_values(tmp_path, monkeypatch):
    import edb.stamp as module

    write_repo(tmp_path, stamp=False)
    monkeypatch.setattr(module, "fingerprint", lambda _: "12345678")
    stamp(tmp_path, "fr", "push-up")
    assert yamlio.read(tmp_path / "i18n/fr/exercises/push-up.yaml")["based_on"] == "12345678"


def test_repo_validates_after_stamping(tmp_path):
    write_repo(tmp_path, stamp=False)
    for ex_id in ("push-up", "barbell-bench-press"):
        stamp(tmp_path, "fr", ex_id)
    assert [i for i in validate(tmp_path).issues] == []
