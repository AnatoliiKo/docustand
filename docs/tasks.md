## In progress

### Add self-hosted runners for private repositories

- Goal: CI of private projects runs on the owner's machines and stays within the $12 of included GitHub Actions compute per month.
- Done when: the template answer `ci_runner` sets `runs-on` of `standard-ci` and `standard-report`; a runner container on the VM `docker` runs one job at a time under the limits of ADR 0036 and re-registers after each job; `standard-ci` of `cinema-ops` passes on it; the Actions usage of `cinema-ops` for one month is under $2.
- Stopped at: five runners with the label `vm-docker` run on the VM `docker` since 2026-11-28; `ci-runner-guard` closes the VM, the other containers, the LAN and the VPNs to them. The Linux jobs of `cinema-ops`, `stockpit`, `manifold`, `kids-wallet` and `my-visits-dashboard` run on them; `cinema-ops` takes `ci_runner: vm-docker` from template 0.12.1, which skips the `mise` cache on self-hosted runners. Volumes per runner keep the tools of `mise` and a fixed workdir, so checkout and `mise` take under 30 s; `standard-ci` of a pull request in `cinema-ops` takes 9-11 min.
- Next: the Actions usage of `cinema-ops` for December.
- Refs: ADR 0036, `template/.github/workflows/standard-ci.yml.jinja` and the report workflow of the template.

### Set up `cinema-ops` as the reference repository

- Goal: one repository shows the whole standard working before docustand reaches other projects.
- Done when: each condition holds and has a row in `docs/pilot-log.md`: `cinema-ops` is on the latest release and `mise run check` passes 3 times in a row with green CI; a Renovate template update merged without the owner; the scheduled report ran on its own; `docs-drift` and `baseline-burndown` ran on schedule, and each opened a PR or ended with `no changes` and no request to the model; `.baselines/` holds only `betterleaks.ignore`; a fresh clone passes `mise install && mise run check`; an agent without context answers the six questions of `README.md`.
- Stopped at: `cinema-ops` is on `v0.20.0`; Renovate merged the template update PR 147 without the owner, see `docs/pilot-log.md`; `mise run check` passed 3 times in a row locally and in CI; `.baselines/` holds only `betterleaks.ignore`. The scheduled report of 2026-12-01 ran on its own on 2026-12-02, see `docs/pilot-log.md`. On `v0.20.0` an agent without context answered the six `README.md` questions, 5 at once and 1 after searching, and hit 21 documentation gaps of `cinema-ops`, see `docs/pilot-log.md`.
- Next: the scheduled maintenance run of 2027-01-01.
- Refs: ADR 0027, ADR 0035, ADR 0038, `cinema-ops` PR 139, PR 140, PR 143, PR 144, PR 148 and PR 149.

### Add the maintenance agent contract

- Goal: a project runs scheduled maintenance jobs through a model provider that the owner picks per project; without a provider every other part of the standard works.
- Done when: `.repo.yaml` accepts `maintain_adapter` and `maintain_schedule` with `none` and `off` as defaults; the `manual` adapter and the provider `openai` on the runner `vm-docker` run `docs-drift` and `baseline-burndown` on `cinema-ops` and open a PR; the adapter folder holds a `README` with the run command.
- Stopped at: the adapter `manual` ran on `cinema-ops` on 2026-11-28: `docs-drift` opened PR 146, `baseline-burndown` ended without changes, see `docs/pilot-log.md`. `cinema-ops` runs `standard-maintain.yml` on `vm-docker` since 2026-11-30; its first `docs-drift` through a provider command got only the 6 documents of the job and answered with no edits, so `provide` moves to an OpenAI-compatible API with read-only context (ADR 0043). `cinema-ops` is on `v0.16.0` with `maintain_provider: openai` and the model `claude-maintain` of the Manifold gateway. Two `docs-drift` runs on 2026-11-30 got valid answers with 2 and 4 document edits and failed in `mise run check` on tests that outlast their timeouts on the loaded VM; the answers were lost, so `provide` stores them (ADR 0044). The third run opened PR 159 with an edit that fixed no drift; probes on the same base commits chose a named context and a code diff over expanded folders (ADR 0045). On 2026-12-01 `cinema-ops` runs monthly; `baseline-burndown` and `dead-code` sent 954 kB of code each without `AGENTS.md`, so the files of a job follow its `files` key (ADR 0046). The first `dead-code` run on 0.19.0 took 30 days of changes, 965 kB for $3.89 without an edit, so `dead-code` takes only modules that lost an importer (ADR 0047).
- Next: the first monthly run on 2027-01-01; `cinema-ops` is on `v0.20.0` with ADR 0047, and its monthly schedule was merged on 2026-12-01 after the slot of that day.
- Refs: ADR 0027, ADR 0035, ADR 0044, ADR 0045, ADR 0047, PR 24, `cinema-ops` PR 145 and PR 146.

### Add the `Done when` table to `reviewer` and the task update to `pr-ready`

- Goal: each pull request states which `Done when` conditions its branch meets, and `docs/tasks.md` follows the review without a manual edit.
- Done when: `reviewer` returns a table with a verdict and evidence for each `Done when` condition; `pr-ready` proposes the edit of `docs/tasks.md` from the table and commits it after the owner's yes; on 3 pull requests of `cinema-ops` the owner rejects 0 `met` verdicts, and each run has a row in `docs/pilot-log.md`.
- Stopped at: `reviewer` returns the `Done when` table and `pr-ready` drafts the task edit, see ADR 0041. `cinema-ops` PR 168 and PR 169 went through `pr-ready`, and the owner rejected 0 `met` verdicts, see `docs/pilot-log.md`.
- Next: 1 more pull request of `cinema-ops` through `pr-ready`.
- Refs: ADR 0029, ADR 0041.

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
- Add identifiers to the lines of the review checklist after 10 reviewer runs in `docs/pilot-log.md` — findings cite rules by quote, and false positives cannot be counted per rule.
- Add an open question marker to the task of a branch, not to the whole `docs/tasks.md` — a marker in one task would block the pull requests of every other task.
- Add a task mode to `project-docs` that checks `Done when` against accepted ADRs and `Use existing solutions first` — conditions are written without a check of verifiability or of conflicts with ADRs.
- Update the `uv` and Copier pins in `skills/` through Renovate — each update of `standard.toml` fails `test_skill_tool_versions_match_standard_toml` until the skills are edited by hand.
- Update the 60-day schedule rule of the operations template of deployed projects to public repositories only — GitHub disables schedules after 60 days without activity only in public repositories, and `cinema-ops` repeated the rule for a private one.
- Update the `node` pin of the template to one place — `standard.toml` and the project `mise.toml` both pin it, and `cinema-ops` drifted to a third version in its `Dockerfile`.
- Add a way to record the review of protected-file changes as done — the report lists the onboarding pull requests of `cinema-ops` every month.
- Update step 5 of `skills/repo-init/references/maintenance.md` for private Free repositories — branch protection answers 403 there, and the step waits for it.
- Review changes to protected files in #54 — they change how checks run outside a template update.
