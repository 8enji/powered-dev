# powered-dev

A repo-local workflow for Claude Code projects. Adds a task board, three rings of merge enforcement, and `/task-start` + `/task-ship` slash commands — so the agent can't accidentally ship half-finished work.

No third-party Python packages required. Language-agnostic. Pairs with the [superpowers](https://github.com/obra/superpowers) plugin.

<!-- TODO: asciinema embed once recorded -->

## A task, end to end

Say your `docs/board/backlog.md` has one entry:

```markdown
## Add a /healthz endpoint
```

1. **`/task-start`** picks the entry and asks `full` vs. `lite`. It scaffolds `docs/superpowers/plans/2026-05-24-add-a-healthz-endpoint.md` with `status: active` and `branch: <current-branch>`, removes the entry from the backlog, and regenerates `docs/superpowers/INDEX.md`. The plan file is the source of truth for what's in flight.

2. **The superpowers plugin takes over** (if installed). It chains into brainstorming for `full` (explore approaches, write a spec, then a plan) or straight to plan-writing for `lite`. The stub becomes a real implementation plan with TDD steps.

3. **You implement.** Edit code, run tests. Nothing about powered-dev gets in your way during the work itself.

4. **Claude Code goes to commit.** A PreToolUse hook runs your gate command before a code commit and blocks the commit on failure. It skips board-only changes. The Git pre-commit hook checks backlog titles and regenerates `INDEX.md` when Superpowers docs are staged.

5. **`/task-ship`** is the end-of-task command. It marks the active plan `done`, drafts a commit message from the diff, commits, pushes, and opens (or reuses) a PR. It then watches CI in the background and prompts you to merge when green — or hands off to systematic debugging if red.

6. **If the agent tries to push before the plan is finished**, a second PreToolUse hook blocks `git push` / `git merge` / `gh pr create` until the plan flips to `done`. `/task-ship` knows about this and can finish the plan inline when the work really is complete.

7. **The PR opens.** GitHub Actions runs `board.py check-pr`, which fails the required check if any plan on the PR's branch is still active. Branch protection turns that into a hard merge block.

To enforce the board gate on GitHub, require the `verify-plan-status` check in your project’s branch protection settings.

## The three rings

| Ring | Where | What it blocks |
|---|---|---|
| **1 — Claude Code hooks** | `.claude/settings.json` PreToolUse | gate command before commit; active-plan check before push/merge/PR |
| **2 — Git pre-commit hook** | `scripts/githooks/pre-commit` | INDEX drift, duplicate backlog titles, malformed frontmatter |
| **3 — GitHub Action** | `.github/workflows/board-gate.yml` | PR check: active plan still on the branch |

## Install

These instructions pin the installer and scaffold to [v0.1.0](https://github.com/8enji/powered-dev/releases/tag/v0.1.0).

In Claude Code, paste this into a git repo where you want the workflow installed:

```
Set up the powered-dev workflow in this repo. The instructions are at https://raw.githubusercontent.com/8enji/powered-dev/v0.1.0/init-workflow.md — fetch them and follow them through.
```

Claude fetches the bootstrap file, asks for a project description and a gate command (e.g., `make all`, `npm run lint && npm test`, `ruff check . && pytest`), wires up the hooks, installs the scaffold, and cleans up after itself.

<details>
<summary>Prefer to install via shell?</summary>

One-time, from any git repo:

```bash
mkdir -p .claude/commands
curl -fsSL https://raw.githubusercontent.com/8enji/powered-dev/v0.1.0/init-workflow.md \
  -o .claude/commands/init-workflow.md
```

Then, in Claude Code:

```
/init-workflow
```

</details>

## Updating an existing installation

Compare your files with the [v0.1.0 scaffold](https://github.com/8enji/powered-dev/tree/v0.1.0/scaffold). Copy `scripts/ship_ci.py` and refresh `task-ship.md`. If you use Codex review, copy `scripts/codex_review.py` and refresh `request-codex-review.md` too. Update `scripts/board.py`, `scripts/claude_hooks/pre_merge_gate.sh` and the board workflow. Merge the new pre-commit command into `.claude/settings.json`, replacing `__GATE_CMD__` with your existing gate. Keep your board, plans, custom hooks and project instructions.

## Requirements

- Python 3.11+ as `python3`, Bash and Git. Setup also uses `curl` and `tar`.
- Authenticated GitHub CLI (`gh`) for `/task-ship` and PR reviews.
- For optional `/request-codex-review`, install and sign in to the Codex CLI. Check that `codex --version` works in Claude Code.

## Development

With `pytest` installed in a development environment, run `python3 -m pytest -q` from the repo root. CI runs the tests, including clean installs with and without Codex, on pushes to `main` and pull requests.

## Pairs with superpowers

Without [superpowers](https://github.com/obra/superpowers), powered-dev creates spec/plan stubs and you fill them. With it, `/task-start` chains into brainstorming → spec → plan → TDD → verify. The `/init-workflow` flow offers to install it for you.

## More

- [How it works](docs/how-it-works.md) — lifecycle, file layout, recovery
- [Customization](docs/customization.md) — gate command, tiers, hooks, frontmatter schema

## License

MIT.
