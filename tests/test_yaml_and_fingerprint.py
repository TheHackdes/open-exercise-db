import pytest

from edb import yamlio
from edb.fingerprint import fingerprint


def test_yaml_traps_are_disabled():
    doc = yamlio.loads("a: no\nb: on\nc: 2026-11-30\nd: true\ne: null\n")
    assert doc == {"a": "no", "b": "on", "c": "2026-11-30", "d": True, "e": None}


def test_duplicate_keys_rejected():
    with pytest.raises(yamlio.YamlError, match="duplicate key 'a'"):
        yamlio.loads("a: 1\na: 2\n")


def test_hygiene():
    assert yamlio.hygiene_problems(b"a: 1\n") == []
    assert len(yamlio.hygiene_problems(b"\xef\xbb\xbfa:\r\n\tb\n")) == 3
    assert yamlio.hygiene_problems(b"a: 1") == ["missing final newline"]


def test_fingerprint_is_stable_and_ignores_aliases():
    text = {"name": "Push-up", "instructions": ["a", "b"], "status": "draft"}
    assert fingerprint(text) == fingerprint(dict(reversed(list(text.items()))))
    assert fingerprint(text) == fingerprint({**text, "aliases": ["Press-up"]})
    assert fingerprint(text) == fingerprint({**text, "status": "reviewed"})
    assert fingerprint(text) != fingerprint({**text, "instructions": ["a"]})
    assert len(fingerprint(text)) == 8
