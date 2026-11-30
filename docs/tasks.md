## In progress

### Add self-hosted runners for private repositories

- Goal: CI of private projects runs on the owner's machines and stays within the $12 of included GitHub Actions compute per month.
- Done when: the template answer `ci_runner` sets `runs-on` of `standard-ci` and `standard-report`; a runner container on the VM `docker` runs one job at a time under the limits of ADR 0036 and re-registers after each job; `standard-ci` of `cinema-ops` passes on it; the Actions usage of `cinema-ops` for one month is under $2.
- Stopped at: five runners with the label `vm-docker` run on the VM `docker` since 2026-11-28; `ci-runner-guard` closes the VM, the other containers, the LAN and the VPNs to them. The Linux jobs of `cinema-ops`, `stockpit`, `manifold`, `kids-wallet` and `my-visits-dashboard` run on them; `cinema-ops` takes `ci_runner: vm-docker` from template 0.12.1, which skips the `mise` cache on self-hosted runners. Volumes per runner keep the tools of `mise` and a fixed workdir, so checkout and `mise` take under 30 s; `standard-ci` of a pull request in `cinema-ops` takes 9-11 min.
- Next: the Actions usage of `cinema-ops` for December.
- Refs: ADR 0036, `template/.github/workflows/standard-ci.yml.jinja` and the report workflow of the template.

### Set up `cinema-ops` as the reference repository

- Goal: one repository shows the whole standard working before docustand reaches other projects.
- Done when: each condition holds and has a row in `docs/pilot-log.md`: `cinema-ops` is on the latest release and `mise run check` passes 3 times in a row with green CI; a Renovate template update merged without the owner; the scheduled report ran on its own; `docs-drift` and `baseline-burndown` ran on schedule and each opened a PR; `.baselines/` holds only `betterleaks.ignore`; a fresh clone passes `mise install && mise run check`; an agent without context answers the six questions of `README.md`.
- Stopped at: `cinema-ops` is on `v0.13.0` with `template_updates: auto` (PR 149) and `standard-ci` runs on `vm-docker`; `mise run check` passed 3 times in a row locally and in CI, see `docs/pilot-log.md`; `.baselines/` holds only `betterleaks.ignore`. Under the load of the full suite on the VM, `apps/server/src/actions/agent-update.test.ts` exceeded 5 s and got a 30 s timeout (PR 144).
- Next: a Renovate template update merged without the owner on the next release; the scheduled runs of the maintenance task below.
- Refs: ADR 0027, ADR 0035, ADR 0038, `cinema-ops` PR 139, PR 140, PR 143, PR 144, PR 148 and PR 149.

### Add the maintenance agent contract

- Goal: a project runs scheduled maintenance jobs through a model provider that the owner picks per project; without a provider every other part of the standard works.
- Done when: `.repo.yaml` accepts `maintain_adapter` and `maintain_schedule` with `none` and `off` as defaults; the `manual` adapter and a provider named by `maintain_provider` on the runner `vm-docker` run `docs-drift` and `baseline-burndown` on `cinema-ops` and open a PR; the adapter folder holds a `README` with the run command.
- Stopped at: the adapter `manual` ran on `cinema-ops` on 2026-11-28: `docs-drift` opened PR 146, `baseline-burndown` ended without changes, see `docs/pilot-log.md`. The template takes the answer `maintain_provider` and runs a job through it with `mise run maintain -- provide <job>` (ADR 0039).
- Next: install a provider command on the runner `vm-docker` and run `provide` on `cinema-ops`; then a scheduled workflow for `maintain_schedule`.
- Refs: ADR 0027, ADR 0035, ADR 0039, PR 24, `cinema-ops` PR 145 and PR 146.

### Add the guard layer for Codex and block AI attribution

- Goal: Codex in a repository of the standard meets the same early guards as Claude Code, and no commit or PR names an AI tool.
- Done when: the template renders `.codex/config.toml` whose `PreToolUse` hooks block `git commit --no-verify`, writes to protected paths and edits of them through `apply_patch` in a `codex exec` run; commitlint rejects `Co-authored-by: Codex <noreply@openai.com>` and the trailers of 8 other AI tools; `check-pr-body` rejects links to AI chat sessions.
- Stopped at: in a `codex exec` run of Codex 0.172.0 on a rendered project on 2026-11-30 the hooks blocked `git commit --no-verify`, a write to `mise.toml` and `apply_patch` edits of `.repo.yaml` and `.codex/`; commitlint and `check-pr-body` reject the attribution of 10 AI tools in tests.
- Next: release the template; trust the hooks with `/hooks` in `cinema-ops` after its update.
- Refs: ADR 0002, ADR 0028.

## Backlog

- Add a triage task that sorts every finding of a new project into tool fixes, baseline entries, code errors and owner decisions — onboarding takes days because nothing sorts the findings; test it on `manifold`.
- Replace the six migration pull requests of `repo-init` with one pull request — each step waits for the merge of the previous one; the owner allows old violations in dated baselines of that pull request; target 30 min of owner time, at most 1 h.
- Set the `repo-init` answers from the code and ask only what the code does not decide — the questions take owner time that defaults save.
- Add a `github-setup` task for vulnerability alerts, branch protection and the report secrets — each project needs these steps by hand.
- Add a Python profile — `stockpit`, `ai-investing` and the Lambda code of `infrastructure` have no stack checks.
- Add a PHP profile for Laravel — `backend-api` has no stack profile.
- Support yarn classic in the `typescript` profile — `mobile-app` uses `yarn@1.22.22`.
- Add a Swift profile — `mac/` of `manifold` gets only the standard checks.
- Implement maintenance jobs started by report findings — the report lists expiring baselines and drift, and nothing acts on them.
- Migrate the `infrastructure` project to the repository standard — second pilot project, results go to `docs/pilot-log.md`.
- Review changes to protected files in #2 — they change how checks run outside a template update.
- Review changes to protected files in #14 — they change how checks run outside a template update.
- Update the pins of docustand tools through Renovate and release automatically — tools of projects move only with a docustand release.
