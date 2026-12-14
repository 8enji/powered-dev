"""Run the documented installation and command snippets in disposable repositories."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from textwrap import dedent

import pytest


SCAFFOLD = Path(__file__).resolve().parents[1]
INSTALLER = (SCAFFOLD.parent / "init-workflow.md").read_text()


def run(*args, stdin=None, expected=0):
    result = subprocess.run(args, input=stdin, text=True, capture_output=True)
    assert result.returncode == expected, (args, result.stdout, result.stderr)
    return result.stdout


def snippet(command, contains):
    text = Path(f".claude/commands/{command}.md").read_text()
    blocks = re.findall(r"```bash\n(.*?)\n *```", text, re.S)
    return next(dedent(block) for block in blocks if contains in block)


def install(repo, codex):
    """Copy exactly the files listed in the two installer tables."""
    always, optional = INSTALLER.split("### Conditionally installed")
    manifest = always + (optional if codex else "")
    for src, dst in re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", manifest, re.M):
        (repo / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SCAFFOLD / src, repo / dst)
    shutil.copy2(SCAFFOLD / ".gitignore", repo / ".gitignore")
    settings = (SCAFFOLD / ".claude/settings.json").read_text()
    (repo / ".claude/settings.json").write_text(settings.replace("__GATE_CMD__", "false"))
    run("git", "init", "-q", "-b", "fixture")
    run("git", "config", "user.email", "fixture@example.invalid")
    run("git", "config", "user.name", "Fixture")
    run("git", "config", "commit.gpgsign", "false")
    run("git", "config", "core.hooksPath", ".git/hooks")
    shutil.copy2("scripts/githooks/pre-commit", ".git/hooks/pre-commit")
    Path(".git/hooks/pre-commit").chmod(0o755)


def test_release_pin_matches_installer():
    version = re.search(r'^VERSION="(v\d+\.\d+\.\d+)"$', INSTALLER, re.M)[1]
    readme = (SCAFFOLD.parent / "README.md").read_text()
    assert readme.count(f"powered-dev/{version}/init-workflow.md") == 2
    assert "archive/refs/tags/$VERSION.tar.gz" in INSTALLER


@pytest.mark.parametrize("codex", [False, True])
def test_clean_install(tmp_path, monkeypatch, codex):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    install(tmp_path, codex)
    assert Path(".claude/commands/task-start.md").exists()
    assert Path(".github/workflows/board-gate.yml").exists()
    assert Path(".claude/commands/request-codex-review.md").exists() == codex
    assert Path("scripts/codex_review.py").exists() == codex
    run("python3", "scripts/ship_ci.py", "--help")

    # Start a task before the first commit. Test both Git and Claude gates.
    board = ["python3", "scripts/board.py"]
    run(*board, "start", "Example feature", "--tier", "full")
    run(*board, "check-pr", "--", "fixture", expected=1)
    hooks = json.loads(Path(".claude/settings.json").read_text())["hooks"]["PreToolUse"][0]["hooks"]
    commit = json.dumps({"tool_input": {"command": "git commit"}})
    push = json.dumps({"tool_input": {"command": "git push"}})
    run("bash", "-c", hooks[0]["command"], stdin=commit)
    Path("TODO.txt").write_text("TODO: first item\nFIXME: another\nNOTODO\n")
    run("git", "add", "TODO.txt")
    run("bash", "-c", hooks[0]["command"], stdin=commit, expected=2)
    run("git", "commit", "-qm", "fixture")
    run("bash", "-c", hooks[2]["command"], stdin=push, expected=2)
    run(*board, "finish")
    run(*board, "check-pr", "--", "fixture")
    run("bash", "-c", hooks[2]["command"], stdin=push)

    scan = snippet("task-ship", "TODO|FIXME")
    assert run("bash", "-c", scan).splitlines() == ["TODO: first item", "FIXME: another"]
    run("git", "commit", "-qm", "finish")
    monkeypatch.setenv("title_val", "Fix login error")
    monkeypatch.setenv("notes_val", "Check $HOME & logs\nKeep spaces")
    monkeypatch.setenv("source_val", "test file:7")
    run("bash", "-c", snippet("task-ship", "scripts/board.py add"))
    assert run("git", "diff", "--cached", "--name-only").strip() == "docs/board/backlog.md"
    backlog = Path("docs/board/backlog.md").read_text()
    assert "## Fix login error\n\nCheck $HOME & logs\nKeep spaces\n\nSource: test file:7" in backlog

    if codex:
        # Exercise the actual background block and a separate wake shell offline.
        cli = tmp_path / "bin" / "codex"
        cli.parent.mkdir()
        cli.write_text("""#!/bin/bash
set -eu
test "$1" = exec
test -s "$4"
test "$5" = --output-last-message
grep -q 'review'
echo '{"summary":"Looks good","findings":[]}' > "$6"
""")
        cli.chmod(0o755)
        monkeypatch.setenv("PATH", f"{cli.parent}:{os.environ['PATH']}")
        monkeypatch.setenv("CODEX_REVIEW_TMP_ROOT", str(tmp_path / "review files"))
        monkeypatch.setenv("review_args", "local")
        run("bash", "-c", snippet("request-codex-review", "codex exec"))
        result = run("bash", "-c", snippet("request-codex-review", "codex_review.py finish"))
        assert "No findings." in result
        assert list(Path("docs/superpowers/reports").glob("codex-review-*.md"))


def test_invalid_document_prevents_partial_board_updates(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    install(tmp_path, codex=False)
    docs = Path("docs/superpowers")
    index = (docs / "INDEX.md").read_bytes()
    (docs / "reports/broken.md").write_text("# Missing frontmatter\n")
    run("python3", "scripts/docs_index.py", "regenerate", expected=1)
    run("python3", "scripts/board.py", "start", "Example", "--tier", "full", expected=1)
    assert not list(docs.glob("plans/*.md"))
    assert not list(docs.glob("specs/*.md"))
    assert (docs / "INDEX.md").read_bytes() == index
