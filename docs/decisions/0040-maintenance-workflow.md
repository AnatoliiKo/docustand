# 0040. Maintenance workflow

Date: 2026-11-30
Status: superseded by ADR 0043

## Context

[ADR 0039](0039-model-provider-contract.md) leaves the runner of a maintenance job open: a schedule in CI, a timer or a manual run. `cinema-ops` runs CI on a self-hosted runner next to the queue service of its provider.

A pull request opened with the default `GITHUB_TOKEN` of a workflow starts no other workflow. The protected default branch requires the checks of `standard-ci`, so such a pull request cannot be merged.

The template already has the report GitHub App: Contents and Pull requests read and write, a secret pair in each repository, and `actions/create-github-app-token` in `standard-report.yml`.

## Decision

- The template renders `standard-maintain.yml` when `maintain_adapter` and `maintain_provider` are not `none`. It runs `mise run maintain -- provide <job>` on the runner of `ci_runner`: one chosen job by hand, and every job on the schedule of `maintain_schedule`, one job at a time.
- The report GitHub App pushes `maintain/<job>` and opens the pull request. Its token is limited to `contents` and `pull-requests` write; the app bot is the commit author.
- The workflow passes no credentials to the provider. The runner holds them, as ADR 0039 sets.
- Exit code `75` of the provider ends the run green with a notice; the next run sends the same key.
- `maintain_schedule` other than `off` needs a provider; a provider needs an adapter.

## Rejected

- The default `GITHUB_TOKEN`: its pull request starts no CI.
- A personal access token: it acts as the owner and expires.
- A second GitHub App for maintenance: one more key pair per repository for the same two permissions.
- A provider credential as a repository secret passed by the workflow: ADR 0039 keeps credentials on the runner, and the template would name the secret of one provider.
- A failed run on exit code `75`: a queue that waits for its worker is not an error.

## Consequences

- A project with a provider needs the report app secrets even when `report_schedule` is `off`; `docs/access.md` lists the app and the provider credentials.
- A runner without the provider command fails the run with the reason from `provide`.
