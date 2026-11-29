## In progress

### Add self-hosted runners for private repositories

- Goal: CI of private projects runs on the owner's machines and stays within the $12 of included GitHub Actions compute per month.
- Done when: the template answer `ci_runner` sets `runs-on` of `standard-ci` and `standard-report`; a runner container on the VM `docker` runs one job at a time under the limits of ADR 0036 and re-registers after each job; `standard-ci` of `cinema-ops` passes on it; the Actions usage of `cinema-ops` for one month is under $2.
- Stopped at: five runners with the label `vm-docker` run on the VM `docker` since 2026-11-28; `ci-runner-guard` closes the VM, the other containers, the LAN and the VPNs to them. The Linux jobs of `cinema-ops`, `stockpit`, `manifold`, `kids-wallet` and `my-visits-dashboard` run on them; `cinema-ops` takes `ci_runner: vm-docker` from template 0.12.1, which skips the `mise` cache on self-hosted runners. Volumes per runner keep the tools of `mise` and a fixed workdir, so checkout and `mise` take under 30 s; `standard-ci` of a pull request in `cinema-ops` takes 9-11 min.
- Next: the Actions usage of `cinema-ops` for December.
- Refs: ADR 0036, `template/.github/workflows/standard-ci.yml.jinja` and the report workflow of the template.

### Add the answer `template_updates` for Renovate template pull requests

- Goal: a project chooses whether Renovate opens template update pull requests and whether it merges them.
- Done when: `template_updates` accepts `none`, `manual` and `auto` with `manual` as default; `auto` merges patch and minor template updates after the required checks pass and keeps major updates manual; ADR 0038 supersedes ADR 0034; `cinema-ops` uses `auto`.
- Stopped at: the answer, the rendered rules of `.github/renovate.json`, tests and ADR 0038 are in PR review.
- Next: a release, then `template_updates: auto` in `cinema-ops`.
- Refs: ADR 0034, ADR 0038.

### Set up `cinema-ops` as the reference repository

- Goal: one repository shows the whole standard working before docustand reaches other projects.
- Done when: each condition holds and has a row in `docs/pilot-log.md`: `cinema-ops` is on the latest release and `mise run check` passes 3 times in a row with green CI; a Renovate template update merged without the owner; the scheduled report ran on its own; `docs-drift` and `baseline-burndown` ran on schedule and each opened a PR; `.baselines/` holds only `betterleaks.ignore`; a fresh clone passes `mise install && mise run check`; an agent without context answers the six questions of `README.md`.
- Stopped at: `cinema-ops` is on `v0.12.2` (PR 148) and `standard-ci` runs on `vm-docker`; `mise run check` passed 3 times in a row locally and in CI, see `docs/pilot-log.md`; `.baselines/` holds only `betterleaks.ignore`. Under the load of the full suite on the VM, `apps/server/src/actions/agent-update.test.ts` exceeded 5 s and got a 30 s timeout (PR 144).
- Next: a Renovate template update merged without the owner on the next release; the scheduled runs of the maintenance task below.
- Refs: ADR 0027, ADR 0034, ADR 0035, `cinema-ops` PR 139, PR 140, PR 143, PR 144 and PR 148.

### Add the maintenance agent contract

- Goal: a project runs scheduled maintenance jobs through a model provider that the owner picks per project; without a provider every other part of the standard works.
- Done when: `.repo.yaml` accepts `maintain_adapter` and `maintain_schedule` with `none` and `off` as defaults; the `manual` adapter and the `manifold` provider run `docs-drift` and `baseline-burndown` on `cinema-ops` and open a PR; the adapter folder holds a `README` with the run command.
- Stopped at: the adapter `manual` ran on `cinema-ops` on 2026-11-28: `docs-drift` opened PR 146, `baseline-burndown` ended without changes, see `docs/pilot-log.md`. The owner chose a provider contract of the template instead of one CI action: a command reads a JSON request and writes JSON edits, and docustand applies the edits.
- Next: an ADR on the provider contract that supersedes the CI adapter of ADR 0035; then the `manifold` provider with a scheduled workflow through Tailscale Funnel.
- Refs: ADR 0027, ADR 0035, PR 24, `cinema-ops` PR 145 and PR 146, `protocol/v1.md` of `manifold`.

## Backlog

- Deploy the Manifold gateway on the VM `docker` and expose only its client routes through Tailscale Funnel — the maintenance workflow of GitHub Actions reaches the gateway only this way, and the worker routes stay in the VPN.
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
