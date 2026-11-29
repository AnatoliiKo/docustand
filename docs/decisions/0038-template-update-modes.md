# 0038. Template update modes

Date: 2026-11-29
Status: accepted
Supersedes: [ADR 0034](0034-automerge-of-non-major-updates.md)

## Context

ADR 0034 kept every Renovate pull request of the `copier` manager manual. Each release of the template then needs a manual merge in every project. In `cinema-ops` 7 template pull requests from `v0.5.2` to `v0.12.2` merged without conflicts, and `standard-ci` caught each conflict of earlier updates. Some projects need no template pull requests at all: detached or rarely edited ones.

## Decision

- The answer `template_updates` sets the template pull requests of Renovate per project: `none`, `manual` or `auto`; the default is `manual`.
- `none`: Renovate opens no template pull request; the owner runs `copier update` by hand.
- `manual`: Renovate opens the pull request at once, and the owner merges it.
- `auto`: Renovate merges patch and minor template updates after the required checks pass; major template updates stay manual.
- Template updates come at once and outside the weekly group in every mode; the age wait does not apply to them, git tags carry no release date.
- Minor, patch, pin and digest updates of other dependencies stay in one weekly pull request on the schedule of ADR 0018, and Renovate merges it after the required checks pass and the update is 3 days old.
- Lock file maintenance pull requests merge after the required checks pass; the age wait does not apply to them (ADR 0032).
- Major updates of other dependencies wait for approval on the dependency dashboard (ADR 0023) and never merge automatically.
- A repository without `standard-ci` on its branches keeps the automatic merge off.
- Vulnerability fixes come at once and outside the group.

## Rejected

- One mode for all projects: a project that rarely changes gets no benefit from template pull requests, and an active one waits for the owner.
- Automerge of major template updates: a major release may need an owner decision.
- Platform automerge: needs branch protection that private Free repositories lack.
- Dependabot: [ADR 0011](0011-renovate-over-dependabot.md).

## Consequences

- With `auto`, a change of protected files by the template reaches the branch without review; the report lists it under «Template updates» (ADR 0028).
- A template update with a conflict fails `check-merge-conflict` and waits for the owner.
- A broken update reaches the branch when the tests miss it; test quality gates the merge.
- With `none`, a project falls behind the template until the owner updates it.
