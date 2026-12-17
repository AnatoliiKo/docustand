# 0049. No Actions minutes of private repositories

Date: 2026-12-17
Status: accepted
Supersedes: [ADR 0036](0036-self-hosted-ci-runners.md) (Windows and Docker image jobs of private repositories on GitHub-hosted runners)

## Context

GitHub-hosted runners of private repositories spend the included Actions minutes of the account. The private repositories of the owner run CI on self-hosted runners, see [ADR 0036](0036-self-hosted-ci-runners.md). Nothing stops a new workflow or a default `ci_runner` from returning a job to GitHub.

## Decision

- `check-runners` of the template fails on a job of a private repository that runs on an `ubuntu-*`, `windows-*` or `macos-*` label.
- Public repositories pass. Their runners stay GitHub-hosted.
- Windows and macOS jobs pass when only `workflow_dispatch` starts them.
- Repositories of the organization `Santasy-app` pass: the organization has its own limit of minutes.
- Jobs that build Docker images are not an exception.
- The check reads the visibility from the Actions event, else from `gh`. An unknown visibility fails when a workflow has a GitHub-hosted job.

## Rejected

- A visibility answer in `.repo.yaml`: the answer goes stale when a repository changes its visibility.
- `ci_runner` as the sign of a private repository: the default is `ubuntu-latest`, and project workflows ignore the answer.
- A pass on unknown visibility: a machine without `gh` then accepts every violation.
- A scheduled report of used minutes: it finds the cost after it is spent.

## Consequences

- A private repository sets `ci_runner` to its runner label before the template update that brings the check.
- A local run of a repository with a GitHub-hosted job needs `gh` with access to it.
- Not detected: a larger GitHub runner with an own label or a `group` without `labels`, and a `runs-on` taken from `vars`, `needs` or the inputs of a caller.
