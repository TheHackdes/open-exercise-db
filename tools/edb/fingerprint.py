"""Fingerprint of a reference-language text, used to detect outdated translations.

A translation records `based_on: <fingerprint of the English text it was written from>`.
When the English text changes, the fingerprint changes and the validator warns that the
translation may need an update. Aliases are excluded: adding a synonym does not stale translations.
"""

from __future__ import annotations

import hashlib
import json

FIELDS = ("name", "description", "instructions", "tips", "common_mistakes")


def fingerprint(translation: dict) -> str:
    payload = {key: translation.get(key) for key in FIELDS}
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:8]
