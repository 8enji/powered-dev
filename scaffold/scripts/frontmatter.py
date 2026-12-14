"""Zero-dependency YAML frontmatter parser.

Handles flat key: value pairs and one level of nested mappings.
Values can be strings or inline lists of strings.
"""

import re
from pathlib import Path
from typing import Any


def parse_frontmatter(path: Path) -> dict[str, Any]:
    """Read a delimited frontmatter block or raise a file-specific error."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path.name}: missing frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError(f"{path.name}: unterminated frontmatter") from None
    try:
        return _parse_yaml_block(lines[1:end])
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from None


def _strip_quotes(val: str) -> str:
    if len(val) >= 2 and (val[0] == val[-1] == '"' or val[0] == val[-1] == "'"):
        return val[1:-1]
    return val


def _parse_value(val: str) -> Any:
    """Parse a YAML scalar value. Returns a list if val is a flow-style list, else a string."""
    val = val.strip()
    if len(val) >= 2 and val[0] == "[" and val[-1] == "]":
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_strip_quotes(item.strip()) for item in inner.split(",")]
    return _strip_quotes(val)


def _parse_yaml_block(lines: list[str]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    parent = None
    for number, line in enumerate(lines, start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"(  )?([a-zA-Z_][a-zA-Z0-9_-]*):\s*(.*)", line)
        if not match:
            raise ValueError(f"invalid frontmatter at line {number}")
        indent, key, value = match.groups()
        if indent:
            if parent is None:
                raise ValueError(f"unexpected indentation at line {number}")
            if result[parent] == "":
                result[parent] = {}
            target = result[parent]
        else:
            parent = key if not value else None
            target = result
        if key in target:
            raise ValueError(f"duplicate key {key} at line {number}")
        target[key] = _parse_value(value)
    return result
