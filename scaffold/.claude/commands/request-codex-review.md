---
description: Request a Codex review for a PR or local-only changes. PR reviews post inline GitHub review comments; local reviews write a repo-local markdown report.
---

Run Codex as a second reviewer on a pull request or on local-only changes.

Arguments (may be empty): `$ARGUMENTS`

## Pre-flight

1. Run `command -v codex && codex --version`. If this fails, stop and ask the user to install the Codex CLI and make it available on PATH.
2. If `$ARGUMENTS` resolves to PR mode (numeric, `owner/repo#N`, GitHub URL, or empty on a non-main branch), verify `gh auth status` exits 0. If not, stop with: "Run `gh auth login` first." Local-change mode does not require GitHub auth.

## Stage 1 — Prepare and dispatch in one background call

Use one `Bash` call with `run_in_background: true`. Set `review_args` to the exact invocation text as a safely quoted literal in that call (empty if omitted). Keep preparation, sourcing and execution together because shell variables do not persist across calls. Record the printed session number for the wake handler.

```bash
REVIEW_DIR=$(python3 scripts/codex_review.py prepare --session "$PPID" -- "$review_args") || exit 1
test -n "$REVIEW_DIR" || exit 1
. "$REVIEW_DIR/dispatch.env" || exit 1
echo "Review session $PPID"
( codex exec \
    --json \
    --output-schema "$CODEX_REVIEW_SCHEMA" \
    --output-last-message "$CODEX_REVIEW_DIR/last-message.json" \
    --sandbox read-only \
    --cd "$CODEX_REVIEW_ROOT" \
    - < "$CODEX_REVIEW_DIR/prompt.txt" \
    > "$CODEX_REVIEW_DIR/codex.jsonl" 2>&1
  echo "__CODEX_EXIT__=$?" > "$CODEX_REVIEW_DIR/status"
)
```

After dispatching, end the assistant turn. The harness notifies when the background process exits.

## Stage 2 — On wake, finalize

If preparation failed, report the error and stop. Use the printed session number from stage 1 in place of `"$PPID"` if the parent process changed.

```bash
python3 scripts/codex_review.py finish --session "$PPID"
```

The helper:
- Loads the latest review directory from `/tmp/codex-review.$PPID.latest` (per-session, set in stage 1).
- Reads `status` to check codex's exit code; on non-zero prints the last 30 lines of `codex.jsonl` and stops.
- Validates the JSON output. On schema violation: PR mode posts a single degraded comment; local mode writes a degraded report.
- Filters findings against the touched-files diff, computes the event (`REQUEST_CHANGES` if any critical else `COMMENT`), assembles the report/payload.
- PR mode: POSTs the review via `gh api`. On 422 with comments-validation failure, retries body-only.
- Local mode: writes `docs/superpowers/reports/codex-review-<id>.md`, runs `python3 scripts/docs_index.py regenerate`, stages the report + INDEX.
- Cleans up the PR worktree (if any).
- Ends with a single summary line: `No findings.`, `Findings: <histogram>`, or `Findings: unparseable ...`.

## Stage 3 — Offer follow-up debugging

Inspect the helper's final stdout line:

- `No findings.` → done. Stop.
- `Findings: ...` (any variant, including `unparseable`) → use `AskUserQuestion` to offer `/systematic-debugging`. Compose the question text from what was printed (e.g. "Codex flagged 1 critical · 0 major · 0 minor · 1 nit. Run /systematic-debugging?"). Options:
  - **Run /systematic-debugging** — invoke the `superpowers:systematic-debugging` skill, passing the local report path (local mode) or PR URL (PR mode) plus the histogram as the bug context.
  - **Skip** — print the report path / PR URL and stop.

## Edge cases

- **Branch protection prevents `REQUEST_CHANGES` from author**: caught by the 422 fallback (retry as `COMMENT` body-only).
- **PR force-pushed mid-review**: `commit_id` pins inline anchors; stale anchors fail validation → degraded body-only path catches it.
- **More findings than GitHub's per-review cap (~250)**: GitHub returns 422; body-only fallback catches it.
- **`$FOCUS` contains shell metacharacters**: the helper writes the focus to the prompt file as text. Never evaluate it as shell code.
- **Forensic files**: `/tmp/codex-review.<session>/<kind>-<key>/` is left in place until the next invocation for the same key overwrites it.
