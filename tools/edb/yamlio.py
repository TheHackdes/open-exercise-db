"""Strict YAML reading.

Differences with yaml.safe_load, all chosen to protect contributors from classic YAML traps:
- duplicate keys are an error (safe_load silently keeps the last one);
- only `true` / `false` are booleans (`no`, `on`, `yes` stay strings);
- dates stay strings (`2026-11-30` is not converted to datetime.date).
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

_BOOL = "tag:yaml.org,2002:bool"
_TIMESTAMP = "tag:yaml.org,2002:timestamp"


class StrictLoader(yaml.SafeLoader):
    pass


StrictLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag not in (_BOOL, _TIMESTAMP)]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
StrictLoader.add_implicit_resolver(_BOOL, re.compile(r"^(?:true|false)$"), list("tf"))


def _construct_mapping(loader: StrictLoader, node: yaml.MappingNode) -> dict:
    loader.flatten_mapping(node)
    seen: set = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        seen.add(key)
    return loader.construct_mapping(node, deep=True)


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


class YamlError(Exception):
    pass


def hygiene_problems(raw: bytes) -> list[str]:
    """Formatting problems that make diffs noisy or break some parsers."""
    problems = []
    if raw.startswith(b"\xef\xbb\xbf"):
        problems.append("file starts with a UTF-8 BOM")
    if b"\r" in raw:
        problems.append("Windows line endings (CRLF); use LF")
    if b"\t" in raw:
        problems.append("tab character; YAML must be indented with spaces")
    if raw and not raw.endswith(b"\n"):
        problems.append("missing final newline")
    return problems


def loads(text: str):
    try:
        return yaml.load(text, Loader=StrictLoader)  # noqa: S506 - StrictLoader derives from SafeLoader
    except yaml.YAMLError as exc:
        raise YamlError(str(exc).replace("\n", " ")) from exc


def read(path: Path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise YamlError(f"not valid UTF-8: {exc}") from exc
    return loads(text)
