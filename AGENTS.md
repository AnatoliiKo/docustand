# docustand

Rules for agents and contributors. `CLAUDE.md` imports this file.

## Structure

| Path | Content |
|---|---|
| `README.md` | Setup, commands, links to the other documents |
| `docs/architecture.md` | System map, data flows, glossary, architecture methodology |
| `docs/decisions/` | ADRs, one decision per file, 80 lines at most |
| `docs/tasks.md` | `In progress` and `Backlog` in the format below |
| `docs/access.md` | Required accesses, owners, secret locations, expiry dates |
| `docs/temp/` | Temporary files of skills and agents; not in git |
| `.repo.yaml` | Project properties and Copier answers |
| `.config/` | Configs of the standard tools and project configs that need no root place |
| `.baselines/` | Known old violations: size, secrets scan, ESLint suppressions, ADRs, comments; entries only shrink |
| `docs/pilot-log.md` | Pilot log: caught defects, false positives, maintenance time |
| `copier.yml`, `template/` | Copier template rendered into other repositories |
| `scripts/` | Python tools: `merge_existing.py` migrates existing repositories |
| `profiles/` | Stack profiles, one Markdown file per stack |
| `.claude-plugin/` | Plugin manifest and marketplace manifest |
| `skills/`, `agents/` | Plugin skills (`SKILL.md` and `references/`) and agents |
| `tests/` | Pytest suite; `tests/integration/` renders the template and runs the gates |

Any other `.md` file, in `docs/` too, fails the check unless its path is in `md_exceptions` in `.repo.yaml`. A generated document names its generator in its first lines, and a test or a check keeps it current.
A root file or folder outside `.mise/data/root-files.txt` fails `check-root` unless it is in `root_files` in `.repo.yaml`.

## Stack

Python 3.13 with `uv`, Copier, hk, pkl. No stack profile is set.
Plugin development: `claude --plugin-dir ~/Dev/docustand`, see `README.md` section `Development`; `/plugin` rewrites `.claude/settings.json`.
Tests: `mise run test`; integration tests: `mise run test -- -m integration`.
Tools: `.mise/conf.d/standard.toml` (standard) and `mise.toml` (project). Commands: `mise tasks`. Hooks: `.config/hk.pkl`. Environment variables: `.env.example`.

## Architecture

- The system map is in `docs/architecture.md`: template, scripts, tests and the flow from `repo-init` to detachment.
- `template/` files are rendered into other repositories; a change there is a change of the standard and needs a test and a `CHANGELOG.md` entry.
- No architecture rules are set in `.repo.yaml`.
- A layer or boundary rule is never bypassed; the architecture check must stay green.

## Working rules

- Start a change with a task in `docs/tasks.md`.
- Run `mise run check` before a commit.
- Never weaken a check. Do not add entries to baselines or suppressions, add exceptions, lower thresholds or edit check configs, `.config/hk.pkl`, `mise.toml`, `.github/workflows/`, `.claude/` or `.codex/` to make a check pass. Fix the cause.
- A deviation from a file of the standard needs an entry with a reason in `overrides` in `.repo.yaml`, approved by the owner.
- Close a Renovate pull request that fails for an outside reason, such as a tool without support of the new major version: Renovate then skips that major version. Add a backlog task that names when to take it.
- Never use `--no-verify`, `git commit -n`, or variables that disable hk steps.
- Change answers in `.repo.yaml` only with `copier update -a .repo.yaml --defaults --data <key>=<value>`.
- Store plans, specs and other output of superpowers skills in `docs/temp/`, not in `docs/`.
- Keep secrets out of the repository.

## Text rules

- Write engineering texts in English: code comments, commits, PRs, documentation, ADRs, tasks, this file. UI strings, localization and test data may use other languages.
- Use a technical, formal style. Use present tense and affirmative sentences. Write no first person, hedging, evaluative words, emoji or rhetorical questions.
- One sentence states one fact. Write numbers with units, dates as `YYYY-MM-DD`, identifiers and paths in backticks.
- State a fact once and link to it elsewhere.
- Use the imperative for actions: commits, tasks, steps.
- Commit messages follow Conventional Commits: `type(scope): what changed`, 72 characters at most. Put the reason in the body when it is not obvious.
- Commit messages and PR descriptions credit no AI tool: no Co-Authored-By trailer of an AI tool, no links to AI chat sessions and no "Generated with" lines.
- PR description: What (1-3 items), Why (1-2 sentences), How verified (commands and results). 20 lines at most. Link a task or ADR instead of retelling it.
- ADR: a `Status:` line, then Context, Decision, Rejected, Consequences; 80 lines at most; no implementation details, they belong in the code or `docs/architecture.md`. An accepted ADR changes only its `Status:` line. A new decision is a new file with a `Supersedes:` line, and the old one gets `Status: superseded by ADR NNNN`. `check-adr` and `check-adr-history` enforce it.
- Task format in `docs/tasks.md`:

```markdown
## In progress
### Add queue heartbeat alert (api, infra)
- Goal: alert when background processing stops.
- Done when: the alarm fires in staging after the worker is stopped for 5 min.
- Stopped at: metric is published; alarm not created.
- Next: alarm definition in `monitoring/`.
- Refs: PR #96.

## Backlog
- Move media transcoding off the API host (api) — transcoding starves API requests.
```

The heading starts with a verb, with repositories in parentheses (none in a single repository). `Done when` is a verifiable condition. A backlog item is one line: action — reason. A finished task is deleted; the result stays in the PR.

## Before a PR

1. Run `mise run check`.
2. Check the diff against the review checklist: the rules that no check enforces.
3. Run `mise run pr-ready`: it runs `mise run check` and stores the HEAD hash for the PR hook.
4. Write the PR description in the format above.

If docustand is installed: /docustand:pr-ready.

## Review checklist

- The docs affected by the diff and `docs/tasks.md` are updated; a fact stays in one place; a generated document names its generator.
- Comments follow `Comments`; comment lines stay under 5 % of a package.
- An ADR records each decision with alternatives and each new dependency, holds no implementation details, and a rewritten ADR keeps its decision.
- The code follows `Use existing solutions first` and repeats no framework facility, installed package or generator.
- No class or component mixes duties; no wrapper over one call, interface with one implementation or abstraction for the future without a reason.
- Tests come with the code and keep every assertion.
- A new exception (ignore entry, disabled rule, allowed word) states its reason.
- A cleanup task states a number in `Done when`.

## Comments

- Write only a reason, a constraint or non-obvious behaviour, in 1-2 lines. Retelling code is not allowed.
- JSDoc and docstrings document the exported public API only; an internal declaration takes a line comment. `check-comments` fails on JSDoc above an internal declaration.
- An ADR reference is one line: `// ADR 0023`. Retelling an ADR in code is not allowed.
- Not allowed: commented-out code, names, dates, "addendum", decision attribution, change history, "added by". `check-comments` fails on dates, addenda, decision attribution and history phrases.
- Use `TODO(#issue)` or `TODO(docs/tasks.md)`.
- Disable a linter rule only with a reason.

## Use existing solutions first

Applies to fundamental and cross-cutting tasks: cache, image processing and compression, file upload, queues and retries, authorization, validation, dates and time zones, localization, logging, payments, clients of external APIs. Use a ready, well-maintained solution. A custom implementation is allowed only when no ready one fits; record the reason in an ADR.

Search order:

1. Framework facilities and already installed packages with their plugins. Example: with TanStack Query installed, caching and API requests go through it.
2. A generator. Typical code from a schema (API clients, types, DTOs, validators) comes from a deterministic generator fed with the specification, not from an agent. Framework generators count (`php artisan make:*` and similar).
3. A new dependency.

"Well-maintained" means: the latest release is at most 12 months old; an organization or several maintainers support it; there are no open vulnerabilities; it is compatible with the stack version and the project architecture.

New dependency: propose 2-3 options with registry data as of the request date: latest release, maintenance, license, size, number of transitive dependencies. Mark the recommended one. The owner chooses; record the decision in an ADR.

Write yourself only the business logic of the project and local code that is needed in one place and has no established solution.
