# Changelog

All notable changes to this repository are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- `check-runners` fails on a job of a private repository that runs on a GitHub-hosted runner, see ADR 0049. Public repositories, repositories of `Santasy-app` and Windows or macOS jobs started only by `workflow_dispatch` pass. A private repository sets `ci_runner` to a self-hosted label before this update.

## 0.20.0 — 2026-12-01

### Changed

- `dead-code` takes only the files whose relative import the changes since the checked commit removed, with the removed lines as read-only context, see ADR 0047, which supersedes ADR 0046. The new `files` value `imports` does it; without such a file the run asks nothing.

## 0.19.0 — 2026-12-01

### Changed

- Every maintenance request holds `AGENTS.md` before the files of the job, see ADR 0046.
- The key `files` of a job in `.maintain/jobs.yaml` picks the files of the job: `all`, `baselines` or `changes`. `baseline-burndown` takes the JSON baseline files with entries and the files they name, and asks nothing without entries. `dead-code` takes the files changed since the checked commit and the files whose import the diff removed, 30 days on a first run.

## 0.18.0 — 2026-12-01

### Changed

- `provide` takes `--context named|changes`, see ADR 0045, which supersedes ADR 0043. `named`, the default, sends the files that the documents name and only the entry files of a named folder, or a folder of at most 5 files whole, instead of every file of the folder. `changes` sends the commits and the code diff since the last checked commit of the job; a diff that removes a string the documents quote comes first. Both leave out tests, fixtures, snapshots and lock files.
- `standard-maintain.yml` runs scheduled jobs with `changes`, adds the input `context` to manual runs and keeps `.git/maintain-checked-<job>` in the cache.

## 0.17.0 — 2026-11-30

### Added

- `provide` stores a valid answer of the API in `.git/maintain-answer-<job>.json`, see ADR 0044. A repeated run with the same job, base commit, model and request takes the stored answer and does not ask the API. `standard-maintain.yml` keeps the file in the GitHub Actions cache with `actions/cache` 6.1.0, also after a failed run.

## 0.16.0 — 2026-11-30

### Changed

- `provide` sends the job to an OpenAI-compatible API instead of a provider command, see ADR 0043: `maintain_provider` is `none` or `openai`, and the runner holds `MAINTAIN_API_URL`, `MAINTAIN_API_KEY` and `MAINTAIN_MODEL`. The request adds read-only context, the tracked files that the files of the job name in backticks, and the list of tracked paths. The answer schema is strict: each edit has `path`, `content` and `delete`. The `maintain` task depends on `openai` 3.60.0.
- `standard-maintain.yml` waits up to 90 min for the answer; exit code `75` no longer exists. A project with `maintain_provider` set to a command name moves to `openai` with `copier update -a .repo.yaml --defaults --data maintain_provider=openai`.

## 0.15.0 — 2026-11-30

### Added

- `.github/workflows/standard-maintain.yml`, rendered when `maintain_adapter` and `maintain_provider` are not `none`, runs `mise run maintain -- provide <job>` by hand and, with `maintain_schedule` `monthly` or `weekly`, every job on that schedule (ADR 0040). The report GitHub App pushes the branch and opens the pull request with `contents` and `pull-requests` write only; the runner holds the credentials of the provider. Exit code `75` of the provider ends the run green with a notice.
- The agent `reviewer` returns a second table with a verdict and evidence for each `Done when` condition of the task: `met`, `not met`, `contradicts` or `outside the diff`, see ADR 0041. A change outside `Goal` is a blocking finding under the rule `Task`.
- The skill `pr-ready` drafts the edit of `docs/tasks.md` from both reviewer tables and commits it after the owner's yes.
- `.codex/config.toml` runs the guard hooks of `.claude/hooks/` in Codex, see ADR 0042: `guard_bash.py --no-ask`, `guard_pr_create.py` and `guard_pr_merge.py` for shell commands, the new `guard_patch.py` for `apply_patch` edits, and a block of the GitHub MCP tools that `.claude/settings.json` denies. Codex skips an `ask` decision, so a write to a protected path is blocked there. Codex runs the hooks after `/hooks` trusts them. `.codex/**` is protected and allowed at the root.

### Changed

- commitlint rule `trailer-no-claude` is now `trailer-no-ai`: it rejects a trailer that names any AI tool or vendor, such as `Co-authored-by: Codex <noreply@openai.com>`, Copilot, Cursor, Gemini or aider.
- `check-pr-body` also rejects links to ChatGPT, Codex, Gemini and Copilot sessions and `Co-authored-by` lines of AI tools.
- The `Text rules` of `AGENTS.md` forbid the credit of any AI tool in commits and PR descriptions.
- `maintain_schedule` accepts `monthly` and `weekly` when `maintain_provider` is set; `maintain_provider` other than `none` needs `maintain_adapter` other than `none`.

### Fixed

- `guard_pr_create` passes `gh pr create` from a checkout without `.repo.yaml` in its root: such a repository is outside the standard and has no `pr-ready`.

## 0.14.0 — 2026-11-30

### Added

- The answer `maintain_provider` (`none` or a command name; default `none`) and `mise run maintain -- provide <job>` implement the model provider contract of ADR 0039: the command on the `PATH` reads a JSON request with the job files and answers with whole-file edits; exit code `75` means no answer yet. `provide` applies only edits inside the paths of the job and runs `publish`. `.maintain/README.md` documents the contract.

## 0.13.0 — 2026-11-29

### Added

- The answer `template_updates` (`none`, `manual`, `auto`; default `manual`) sets the Renovate pull requests of the template, see ADR 0038: `none` turns them off, `manual` keeps the owner merge, `auto` merges patch and minor template updates after the required checks pass. `.github/renovate.json` renders from `renovate.json.jinja`; under `manual` it is unchanged.

## 0.12.2 — 2026-11-28

### Fixed

- `guard_pr_create` and `guard_pr_merge` judge the repository a command targets, not the session folder. Both follow `cd` and `pushd` in the same command. `guard_pr_create` reads the `pr-ready` mark of the checkout whose remote matches `-R`, `--repo` or `GH_REPO`, found among the hook's cwd and the `cd`, `pushd` and `git -C` directories of the command, and passes when no such checkout is known. `guard_pr_merge` blocks a merge after an unresolvable `cd` until it names `-R OWNER/REPO` or a PR URL.
- `mise run maintain -- run` prints its steps before the output of the agent command and the commit after it; a piped stdout printed them after the agent and after an error.
- The job `docs-drift` excludes `.maintain/**`: the documents of the contract are protected, and an edit of them failed the whole run.

## 0.12.1 — 2026-11-28

### Changed

- A self-hosted `ci_runner` turns off the cache of `jdx/mise-action` in `standard-ci` and `standard-report`: the runner keeps the tools between jobs, and the upload of about 290 MB to the GitHub cache took 1.5–2 min on the VM `docker`.

## 0.12.0 — 2026-11-28

### Added

- The answer `ci_runner` (default `ubuntu-latest`) sets `runs-on` of `standard-ci` and `standard-report`: a label that starts with `ubuntu-` stays a GitHub-hosted runner, any other label renders `[self-hosted, <label>]`, see ADR 0036.

## 0.11.0 — 2026-11-25

### Added

- The answers `maintain_adapter` (`none`, `manual` or an own adapter name; default `none`) and `maintain_schedule` (`off`, `monthly`, `weekly`; default `off`, other values are rejected until a CI adapter exists) and the maintenance contract of ADR 0035. A project with an adapter gets `.maintain/` (manifest, instructions of `docs-drift`, `baseline-burndown` and `dead-code`, `README.md`), the task `maintain` (`prompt`, `start`, `publish`, `run`) and, for `manual`, `.maintain/manual/run`. Every job ends in a pull request from `maintain/<job>`; `publish` reads the job limits from the base commit and lets baselines only shrink.
- `.mise/lib/protected.py` holds the protected-path and glob helpers of `report`, `check-md-placement` and `maintain`.
- The answer `language` (`en`, `ru`, `auto`; default `en`) sets the language of comments and Markdown documents, see ADR 0033. `check-comments` and the new `check-md-language` share the detector `.mise/lib/language.py`; `detect-language` resolves `auto` for `repo-init`; `AGENTS.md` renders its text rules per language. Under `ru`, `README.md`, `docs/access.md`, `docs/architecture.md`, `docs/operations.md` and the project configs `.config/eslint.project.mjs` and `.config/dependency-cruiser.cjs` render in Russian; `copier update` skips existing files, so translate them by hand when the answer changes.

### Changed

- `check-comments` and `check-md-language` name both ways to quote a UI string, «» and backticks, in the hint of a language finding.
- The `ask` rules of `.claude/settings.json` also cover `.maintain/**`, `.mise/**`, `mise*.toml`, `.mise*.toml`, `hk.*` and `.hkrc.pkl`: `.mise/config.toml`, `mise.local.toml` and `hk.local.pkl` replace the tasks of `mise run check` and were not protected.
- Renovate merges the weekly `non-major dependencies` pull request and the lock file maintenance pull request after the external checks pass; major updates and `copier` updates stay manual, see ADR 0034.
- The template pins hk 2.13.0, pkl 0.33.1, uv 0.13.9, betterleaks 1.10.1, typos 1.52.2, rumdl 0.3.5, node 26.13.1, terraform 1.17.2, tflint 0.66.0, jscpd 5.4.3 and `jdx/mise-action` 5.2.10.

### Fixed

- `rumdl` rule MD076 accepts a blank line inside a list item (a code block or a second paragraph) through `allow-loose-continuation = true` in `.config/rumdl.toml`; a list with blank lines between only some items still fails. The rule stays enabled.
- `typos` skips the `_commit` line of `.repo.yaml`: a commit hash that ends in a two-letter word, as in `git describe` output, read as a typo and failed the hook at random. `.config/typos.toml` is written once (`_skip_if_exists`), so an existing project adds this to the table `[default]` of its file by hand: `extend-ignore-re = ["(?m)^_commit: .*$"]`. Other lines of `.repo.yaml` stay checked.

## 0.10.2 — 2026-11-16

### Fixed

- Lock file maintenance pull requests no longer wait for `renovate/stability-days` for good: Renovate has no release timestamps for them, and the package manager applies its own age limit, see ADR 0032.

### Added

- `AGENTS.md` tells to close a Renovate pull request that fails for an outside reason and to add a backlog task for the skipped major version.

## 0.10.1 — 2026-11-16

### Changed

- The template pins hk 2.12.0 in `.mise/conf.d/standard.toml` and `.config/hk.pkl`.
- The template renders with the Jinja line statement prefix `#%`; `.mise/conf.d/standard.toml` lists `pipx:check-jsonschema` after the profile tools, see ADR 0031.
- `.github/renovate.json` ignores `**/.mise/conf.d/standard.toml`: Renovate drops any file whose path contains an ignored entry, and the bare entry hid the template source from docustand's own Renovate.

## 0.10.0 — 2026-11-16

### Added

- `check-eslint-suppressions` fails when an entry of `.baselines/eslint-suppressions.json` has no `until` date or is past it; `--stamp` dates the entries 90 days ahead, see ADR 0030.

### Changed

- An entry of `.baselines/size.json` is `{"lines": n, "until": "YYYY-MM-DD"}`; `check-size` fails on an entry without a date or past it, and `--write-baseline` dates new entries 90 days ahead.
- `check-baseline` fails when an `until` of the size or ESLint baseline moves later.
- The scheduled report lists the earliest `until` of the ESLint suppressions of a file among the baseline entries that expire soon.

## 0.9.0 — 2026-11-13

### Added

- `AGENTS.md` has the section `Review checklist`: one line per rule that no check enforces, see ADR 0029.
- The plugin skill `pr-ready` runs the checks, has the read-only agent `reviewer` check the branch diff against the checklist and drafts the PR description.

### Changed

- `Before a PR` in `AGENTS.md` refers to the review checklist instead of listing the review steps.

## 0.8.1 — 2026-11-13

### Changed

- The scheduled report treats a pull request that changes `_commit` in `.repo.yaml` as a template update by any author; the files the template renders are no protected-file findings there, see ADR 0028.
- A changed or deleted `.baselines/` file is no protected-file finding: `check-baseline` lets a pull request only shrink it.

## 0.8.0 — 2026-11-13

### Added

- The scheduled report lists pull requests without an update for 14 days and tasks in progress whose lines have not changed for 30 days, see ADR 0027.
- The scheduled report lists the entry count of each non-empty `.baselines/` file for information and reports baseline entries that expire within 30 days.

## 0.7.1 — 2026-11-13

### Changed

- `check-doc-paths` skips a document with the line `<!-- doc-paths: another repository -->` and treats `NNNN`, `YYYY` and `XX` as placeholders, see ADR 0026.

## 0.7.0 — 2026-11-13

### Added

- `check-doc-paths` fails when a Markdown document names a repository path in backticks that does not exist; ADRs and `CHANGELOG.md` are not checked, see ADR 0025.

### Changed

- `check-comments` reports comments not in English and reads `.cjs`, `.mts`, `.cts`, `.jsx`, `.pkl`, `.ps1`, `.yml`, `.yaml`, `.toml`, Dockerfiles and ignore files; the findings use the comments baseline.
- The template `.config/knip.json` states the reason of each entry in a comment; knip reads the file as JSONC.
- A deployed project keeps the scheduled workflow note in `docs/operations.md` only; `README.md` renders `## Maintenance` without `docs/operations.md`.

## 0.6.0 — 2026-11-12

### Changed

- `check-md-placement` allows in `docs/` only `architecture.md`, `tasks.md`, `access.md` and `operations.md`; another document needs an entry in `md_exceptions`, see ADR 0024.
- `check-comments` fails on a JSDoc block without tags above a non-exported declaration or a private member; the findings use the comments baseline.

### Added

- `check-adr-history` lets an ADR of `.baselines/adr.json` be rewritten when the same change drops its baseline entry.

## 0.5.2 — 2026-11-12

### Changed

- Renovate opens a pull request for a major update only after approval in the Dependency Dashboard issue, see ADR 0023.

## 0.5.1 — 2026-11-12

### Fixed

- `check-root --since` accepts a project file that keeps 80 % of its lines at the new path: the move itself edits paths such as `tsconfigRootDir`, and the update of `cinema-ops` failed the check.
- The «Update across 0.5.0» procedure restores the project files after `copier update`: a commit that only moves them fails the hooks of 0.4.x.

## 0.5.0 — 2026-11-11

### Changed

- Standard configs move from the root to `.config/`: `hk.pkl`, `lychee.toml`, `typos.toml`, `rumdl.toml`, `commitlint.config.mjs`, and for TypeScript `eslint.project.mjs`, `dependency-cruiser.cjs`, `dependency-cruiser.standard.cjs`, `knip.json`, `jscpd.json`; `renovate.json` moves to `.github/`, see ADR 0022.
- Baselines move to `.baselines/`: `size.json`, `betterleaks.ignore`, `eslint-suppressions.json`.
- The update is manual: move the project files first, see `skills/repo-init/references/maintenance.md`, «Update across 0.5.0».

### Added

- `check-root` names the new place of a moved file; `check-root --since BASE` in CI fails a pull request that lost the content of a project config.

## 0.4.1 — 2026-11-11

### Fixed

- `check-adr-history` ignores blank lines: the `Status:` line that 0.4.0 adds to ADR 0000 comes with a blank line, and the update of `cinema-ops` failed the check.

## 0.4.0 — 2026-11-11

### Added

- `check-root`: tracked root entries come from `.mise/data/root-files.txt` and the new answer `root_files`, see ADR 0021.
- `check-adr`: `Status:`, the four sections, 80 lines at most and `Supersedes:` links; `check-adr-history` in CI keeps accepted ADRs unchanged except `Status:`.
- `check-comments` fails on dates, addenda, decision attribution and change history in comments.
- `.baselines/adr.json` and `.baselines/comments.json` hold old violations with an `until` date; `check-baseline` keeps them shrinking.

### Changed

- The template ADR 0000 has a `Status:` line; `AGENTS.md` states the comment, ADR and root rules.
- A project with a source folder in the root, an old ADR or a history comment needs `root_files` and `--write-baseline` on this update: see `skills/repo-init/references/migration.md` step 10.

## 0.3.13 — 2026-11-11

### Fixed

- `standard-ci` skips the checks of a push only when the merged pull request has a completed, successful `check` run on its head: `cinema-ops` PR 105 was merged 5 min before its CI finished, and the push ran no checks.
- The TypeScript profile runs `.dependency-cruiser.standard.cjs` as its own hook step: a project rule named `no-circular` or a wider `exclude` replaced the standard rule through `extends`.

### Added

- Renovate refreshes the lock file every Monday, and the report lists open high and critical vulnerability alerts; the report app needs Dependabot alerts read, see ADR 0019.
- The TypeScript profile protects `package.json`, `tsconfig*.json`, `vitest.config.*` and `vitest.workspace.*` at any depth, see ADR 0020; the report skips Renovate commits in every Renovate pull request.
- `standard-ci` runs `npm run --if-present build` for TypeScript after the checks.

## 0.3.12 — 2026-11-11

### Changed

- Template `renovate.json` groups minor, patch, pin and digest updates into one weekly pull request `non-major dependencies` on Monday and drops the auto-merge of patches, see ADR 0018: one CI run a week instead of one per dependency.
- Vulnerability fixes and `copier` updates of the template stay outside the group and the schedule.

## 0.3.11 — 2026-11-11

### Fixed

- Template `standard-report.yml` gives the step Report of a TypeScript repository a 4 GB Node heap: the push of the `report` branch runs the pre-push hook, and type-aware ESLint ran out of the 2 GB heap.

## 0.3.10 — 2026-11-11

### Fixed

- Template `report` task reads merged PRs and their check results with a GraphQL query instead of `gh pr list --json statusCheckRollup`: `gh` also reads the workflow run of each check, which needs Actions read; the report app keeps Checks and Commit statuses read only.

## 0.3.9 — 2026-11-10

### Fixed

- Template `standard-report.yml` checks external links in the tracked Markdown files, as the `lychee` hook: `lychee .` of `cinema-ops` failed on HTML fixtures of external sites and the root-relative links of the web panel.

## 0.3.8 — 2026-11-10

### Fixed

- Template `standard-report.yml` gives type-aware ESLint of `fresh-install` the 4 GB heap of `standard-ci.yml`: the job of `cinema-ops` ran out of memory.
- The report GitHub App needs Checks read and Commit statuses read: `gh pr list` reads `statusCheckRollup`, and the `cinema-ops` report failed with «Resource not accessible by integration». `SKILL.md` and `docs/access.md` list the permissions.

## 0.3.7 — 2026-11-10

### Fixed

- Template `report` prints the error output of a failed `gh` call: the first `cinema-ops` report run failed on `gh pr list` with only an exit status in the log.

## 0.3.6 — 2026-11-10

### Fixed

- Template `standard.toml` of TypeScript projects installs the Node dependencies in the `mise install` hook: a fresh clone of `cinema-ops` set up by the README failed `mise run check` and `mise run test` without `node_modules`.

## 0.3.5 — 2026-11-10

### Fixed

- Template `check-gitignore-block` fails when a rule of `.gitignore` ignores a file the template renders for the answers of `.repo.yaml`: a project rule `data/` matched `.mise/data/`, so `size-limits.json` and `task-verbs.txt` stayed out of git. The check runs `git check-ignore --no-index` on the list of standard files; a test keeps the list equal to the rendered files.

## 0.3.4 — 2026-11-10

### Fixed

- Template `standard-ci.yml` sets `NODE_OPTIONS=--max-old-space-size=4096` for `mise run check` in TypeScript projects: type-aware ESLint of `cinema-ops` (1144 files, 2.6 GB peak) ran out of the 2 GB default heap of the runner.
- Skill `repo-init` passes `required_ci_branches` with the default branch also when the plan has no branch protection: `cinema-ops` with the default branch `dev` got `[main]` and no CI runs.

## 0.3.3 — 2026-11-09

### Fixed

- Template `check-env-example` reads the whole name of a variable: `process.env['SystemDrive']` was reported as `S`; names with lower case letters are OS variables and are ignored.

## 0.3.2 — 2026-11-09

### Changed

- Template `typos.toml` is written once and belongs to the project (ADR 0017); it is protected.
- Template `check-baseline`: `.betterleaksignore` is a baseline of every stack and may not grow; `.claude/settings.json` protects it.
- Template `check-env-example` ignores `CI` and variables starting with `GITHUB_` or `RUNNER_`.

## 0.3.1 — 2026-11-09

### Changed

- Template `hk.pkl`: a part of `architecture` may be a mapping `{style, script}`; for an FSD part with `script` the `steiger-<n>` step runs `npm run --silent <script>` instead of `steiger <part>`. `repo.schema.json` accepts that form.
- Template `eslint.config.mjs`: the parser options come before the rules of `eslint.project.mjs`, so `allowDefaultProject` of a project is kept; the standard rules still come last.

## 0.3.0 — 2026-11-09

### Changed

- Template `report`: the commit of the `report` pull request has the report app bot as its author (`<app-slug>[bot]`, `<id>+<app-slug>[bot]@users.noreply.github.com`); `standard-report.yml` passes `REPORT_APP_SLUG`.
- Template `report`: `docs/tasks.md` gets one backlog line `- <action> — <reason>` per kind of finding instead of one per item; the date moves to the pull request description.
- Template `report`: a run without findings closes the open `report` pull request with the comment `no findings in the report of <date>`.
- Template `standard-report.yml`: `create-github-app-token` takes `client-id` from the secret `REPORT_APP_CLIENT_ID` instead of the deprecated `app-id`; a repository sets `REPORT_APP_CLIENT_ID` before it merges this update, and deletes `REPORT_APP_ID` after a green report run.
- Template `report`: a Renovate pull request that changes `_commit` in `.repo.yaml` goes to the section `Template updates` with its version; such a section alone opens no pull request and adds no backlog line. Files changed by other authors in that pull request stay in `Protected files`.
- `repo-init` audit enables vulnerability alerts when `gh api repos/{owner}/{repo}/vulnerability-alerts` answers 404.

## 0.2.0 — 2026-11-07

### Added

- Profile `typescript` (`profiles/typescript.md`, ADR 0015): Prettier and ESLint without type information before a commit; types, ESLint with type information, tests, dependency-cruiser `no-circular`, knip and Steiger for FSD parts before a push; jscpd on pull requests. `eslint.config.mjs` applies the standard complexity rules after the project rules in `eslint.project.mjs` and drops global ignores of the project. CI installs the Node dependencies with pnpm or npm.
- ADR 0016: `eslint.project.mjs`, `knip.json` and `.dependency-cruiser.cjs` are written once, belong to the project and are protected; the template brings no Prettier config.
- `detect-stack` reports `typescript` for a root `package.json` with a `tsconfig.json` at any depth, and reads `next` and `expo` from every `package.json`.
- Task `check-size` for every stack: limits per extension in `.mise/data/size-limits.json`, old large files in `.size-baseline.json`; outside CI the baseline follows staged renames and shrinking files.
- `check-baseline` compares `eslint-suppressions.json` by the sum of counts, `.size-baseline.json` by entries, lines and each kept entry, and `.jscpd.json` by the threshold.
- Allowed licenses of dependencies in `skills/repo-init/references/licenses.md`.

### Changed

- `check-env-example` reads `process.env.X` and `process.env["X"]` for `typescript` and ignores `ESLINT_NO_TYPES`.
- `.claude/settings.json` asks before edits of `.size-baseline.json` and, for `typescript`, of the profile configs, the project-owned check configs, the Steiger config and the baselines; the report lists their changes.

## 0.1.5 — 2026-11-06

### Changed

- Template `standard-ci`: on a push to a required branch, a commit of a merged pull request skips `mise run check`; CI runs `check-baseline` against the previous tip and `check-pr-commits` over the pushed range. A direct push runs every check. The new task `ci-merged-pr` asks the pulls API and answers false on any error; the workflow reads pull requests (`pull-requests: read`).

### Added

- ADR 0014: the `typescript` profile is the base layer of the `nextjs` and `expo` profiles.
- `README.md` section `Update` and `repo-init` skill: resolving conflicts in a Renovate template update pull request on the Renovate branch; Renovate no longer rebases the branch after a commit by another author.

## 0.1.4 — 2026-11-06

### Fixed

- Template `check-gitignore-block`: `git check-ignore` confirms that `.claude/settings.json` and `.claude/hooks/guard_bash.py` are not ignored and `CLAUDE.local.md` is ignored. A rule `.claude/` before the block disabled the negations of the block, and the check passed.

## 0.1.3 — 2026-11-06

### Fixed

- Template `renovate.json`: rules with `overridePackageName` expand the Copier source shorthands `gh:` and `gl:` to `https://github.com/` and `https://gitlab.com/`. Renovate passed `gh:owner/repo` to the `git-tags` lookup unchanged, the lookup returned no result, and no `copier update` pull request opened.
- Template `renovate.json` has no `.jinja` suffix: Copier copies it unrendered, so the Handlebars templates of Renovate stay intact.

## 0.1.2 — 2026-11-06

### Added

- `README.md` section `Development`: `claude --plugin-dir` loads the plugin from the working copy without rewriting `.claude/settings.json`.

### Changed

- `LICENSE`: MIT-0 (MIT No Attribution) instead of MIT; copies of template scripts need no copyright notice. The copyright holder is Anatolii Kostenko.
- Template `report`: without the report app the vulnerability alert check does not run; the section `Vulnerability alerts` reads `Not checked, needs the report app` instead of the false finding `not enabled or not readable`.

### Fixed

- Template `hk.pkl`: the comment of `check-merge-conflict` no longer names `copier update`, so a detached project contains no `copier update` mention; the integration test `test_detached_project_passes_without_docustand` failed on `v0.1.1`.

## 0.1.1 — 2026-11-06

### Added

- `LICENSE`: MIT. The template does not render a license into projects.
- `README.md` section `Install`: the marketplace and plugin install commands for a repository without `.claude/settings.json`.
- Template `hk.pkl`: step `check-merge-conflict` (hk builtin, `--assume-in-merge`) in `pre-commit` and `check`, so conflict markers of a `copier update` fail CI.

### Changed

- Template `renovate.json`: the `copier` manager has no `minimumReleaseAge` and no automerge. Git tags carry no release date, so Renovate 42+ held template updates as pending forever; a patch update of the template automerged, also with unresolved conflicts.
- Template `standard-report.yml`: without the secret `REPORT_APP_ID` the job skips the app token, collects the findings with the default token (`contents: read`, `pull-requests: read`), writes them to the job summary and fails with `report app is not configured, see docs/access.md`; `fresh-install` still runs when due.
- Template `report`: the findings go to `GITHUB_STEP_SUMMARY` on every run.

### Fixed

- Skill `repo-init`: sibling repositories alone no longer trigger the multi-repository question; an empty GitHub plan field counts as `free`; questions over the question tool limit go in consecutive calls.

## 0.1.0 — 2026-11-06

### Added

- `README.md` with usage, levels, update, detach and requirements.
- Architecture decision records `0001` to `0013` in `docs/decisions/`.
- Plugin manifest `.claude-plugin/plugin.json` and marketplace `.claude-plugin/marketplace.json`; the plugin `version` equals the topmost released version of this file.
- Skill `repo-init`: new repository, migration, audit and update, answer changes, detach.
- Skills `project-docs` and `quality-gates`, ported to the repository standard.
- Agent `inventory`: read-only documentation inventory for the migration.
- Template `guard_bash.py`: a Bash command that writes to a path of an `Edit(/<path>)` rule in `permissions.ask` returns the PreToolUse decision `ask`; writes are redirections, `tee`, `sed -i`, `perl -i`, `cp` and `mv`; a block wins over an ask; a `dir/**` rule covers `dir` itself; matching ignores case; an unparsable command asks when its text names a protected path next to a write marker.
- Template `_shell.py`: the guard hooks unwrap `doas`, `setsid`, `stdbuf` and `find -exec`, and follow nested `eval` and `sh -c` up to 8 levels.

### Changed

- Template `standard-ci.yml`: the log records `git --version`, which shows whether hk hooks run in git config mode (Git 2.54+).
- `check-baseline`: a baseline file absent at the base ref passes only when `.repo.yaml` did not exist at the base, `_commit` changed, or `stack` changed and the file belongs to an added profile; a missing or invalid current `.repo.yaml` allows nothing; each new baseline file is printed with the reason.
- Scheduled `report`: section `New baseline files` lists the baseline files each merged pull request added, renamed or copied.

### Fixed

- Template `check-comments`: `.py` files are scanned with `tokenize`, so a `# TODO` inside a string or docstring is not a finding; a file that does not tokenize falls back to the line scan.
- Template `guard_bash.py`: options of `sudo` (including `-R`), `time`, `exec`, `command` and BSD `xargs` are skipped, so `sudo -u bob git commit -n` is blocked; a redirection before the command and `--` after `sh -c` no longer hide it.
- Template `docs/access.md`: the report GitHub App row with its secrets and permissions renders whenever reports are on; the scheduled Claude task row renders only at the full level.
