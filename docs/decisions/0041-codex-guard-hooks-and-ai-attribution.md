# 0041. Codex guard hooks and AI attribution

Date: 2026-11-30
Status: accepted

## Context

- The early guards of the standard are Claude Code hooks and permissions in `.claude/`; Codex reads `AGENTS.md` but not `.claude/`.
- Codex 0.172.0 runs `PreToolUse` hooks from a trusted project's `.codex/config.toml` with the stdin fields of Claude Code; exit code 2 blocks the call.
- Codex skips a `PreToolUse` decision `ask` and runs the call.
- Codex edits files through `apply_patch`, which no shell hook sees.
- The Codex trailer `Co-authored-by: Codex <noreply@openai.com>` and its «Generated with» line come from an account setting, not from a project file.
- commitlint rejected trailers that name Claude or Anthropic only.

## Decision

- The template renders `.codex/config.toml`; its hooks run the scripts of `.claude/hooks/`, so both agents share one implementation and one protected list.
- Under Codex a write to a protected path is blocked instead of asked: `guard_bash.py --no-ask` and `guard_patch.py` for `apply_patch`.
- Hooks also block the GitHub MCP tools that `.claude/settings.json` denies.
- commitlint rejects a trailer that names any AI tool or vendor; `check-pr-body` rejects links to AI chat sessions and `Co-authored-by` lines of AI tools.

## Rejected

- Codex `execpolicy` rules: they match a command prefix and cannot judge redirections, paths or the CI state of a pull request.
- A copy of the hooks in `.codex/hooks/`: two copies drift apart.
- A setting of the project that turns off the Codex attribution: Codex reads it from the account only.

## Consequences

- An owner trusts the Codex hooks once per checkout with `/hooks`; until then Codex runs without them, and hk and CI stay the backstop.
- Codex never edits a protected file; the owner makes such a change.
- A trailer that names a tool such as Cursor or Copilot fails commitlint even for a human-written commit.
