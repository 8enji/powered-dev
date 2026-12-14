"""Tests for the zero-dep YAML frontmatter parser."""

from pathlib import Path

import pytest

from frontmatter import parse_frontmatter


def _write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "test.md"
    p.write_text(content, encoding="utf-8")
    return p


def test_simple_frontmatter(tmp_path):
    p = _write(tmp_path, "---\nstatus: active\ntype: plan\ndate: 2026-05-21\nsummary: Test\n---\n\n# Body\n")
    fm = parse_frontmatter(p)
    assert fm["status"] == "active"
    assert fm["type"] == "plan"
    assert fm["date"] == "2026-05-21"
    assert fm["summary"] == "Test"


def test_nested_related(tmp_path):
    content = "---\nstatus: active\ntype: plan\ndate: 2026-05-21\nsummary: Test\nrelated:\n  spec: foo-design.md\n  pr: 42\n---\n\n# Body\n"
    p = _write(tmp_path, content)
    fm = parse_frontmatter(p)
    assert fm["related"] == {"spec": "foo-design.md", "pr": "42"}


def test_no_frontmatter(tmp_path):
    p = _write(tmp_path, "# Just a heading\n\nSome text.\n")
    with pytest.raises(ValueError, match="missing frontmatter"):
        parse_frontmatter(p)


def test_unterminated_frontmatter(tmp_path):
    p = _write(tmp_path, "---\nstatus: active\n# No closing delimiters\n")
    with pytest.raises(ValueError, match="unterminated frontmatter"):
        parse_frontmatter(p)


def test_quoted_values(tmp_path):
    p = _write(tmp_path, '---\nstatus: active\nsummary: "A quoted: value"\n---\n')
    fm = parse_frontmatter(p)
    assert fm["summary"] == "A quoted: value"


def test_empty_value(tmp_path):
    p = _write(tmp_path, "---\nstatus: active\nbranch:\n---\n")
    fm = parse_frontmatter(p)
    assert fm["branch"] == ""


def test_multiline_nested(tmp_path):
    content = "---\nstatus: done\ntype: plan\ndate: 2026-05-21\nsummary: Test\ntier: full\nrelated:\n  spec: design.md\n  pr: 99\n---\n"
    p = _write(tmp_path, content)
    fm = parse_frontmatter(p)
    assert fm["tier"] == "full"
    assert fm["related"]["spec"] == "design.md"
    assert fm["related"]["pr"] == "99"


def test_parse_flow_list_at_top_level(tmp_path):
    """Flow-style list at the top level parses to a Python list of strings."""
    p = _write(tmp_path, "---\nstatus: done\ntags: [a, b, c]\n---\n")
    fm = parse_frontmatter(p)
    assert fm["tags"] == ["a", "b", "c"]


def test_parse_flow_list_inside_nested_mapping(tmp_path):
    """Flow-style list inside `related:` parses to a Python list."""
    content = "---\nstatus: done\ntype: spec\ndate: 2026-05-24\nsummary: Test\nrelated:\n  prs: [42, 51]\n---\n"
    p = _write(tmp_path, content)
    fm = parse_frontmatter(p)
    assert fm["related"] == {"prs": ["42", "51"]}


def test_parse_empty_flow_list(tmp_path):
    """An empty flow list parses to an empty Python list."""
    p = _write(tmp_path, "---\nstatus: done\ntags: []\n---\n")
    fm = parse_frontmatter(p)
    assert fm["tags"] == []


def test_parse_flow_list_with_quoted_strings(tmp_path):
    """Quoted items in a flow list have their quotes stripped."""
    p = _write(tmp_path, '---\nstatus: done\ntags: ["a", "b"]\n---\n')
    fm = parse_frontmatter(p)
    assert fm["tags"] == ["a", "b"]


@pytest.mark.parametrize("block", ["key:\n  - a", "key: a\nkey: b", "missing colon"])
def test_invalid_frontmatter(tmp_path, block):
    p = _write(tmp_path, f"---\n{block}\n---\n")
    with pytest.raises(ValueError, match="test.md"):
        parse_frontmatter(p)
