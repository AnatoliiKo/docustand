# 0039. Model provider contract

Date: 2026-11-29
Status: superseded by ADR 0043
Supersedes: [ADR 0035](0035-maintenance-agent-contract.md)

## Context

[ADR 0035](0035-maintenance-agent-contract.md) runs a maintenance job through an agent command that edits the work tree, and plans one CI adapter on an existing action. The `manual` adapter ran `docs-drift` and `baseline-burndown` on `cinema-ops` on 2026-11-28.

A CI action with an agent needs an API key in each repository. Owners reach models in different ways: an API key, a model subscription behind a queue service of their own, another service. A queue service answers later than a CI job runs, and its model may have no access to the repository.

The template is public. A provider of one owner in the template publishes the design of that owner's service.

## Decision

- A maintenance run has three independent parts: the job (what: `.maintain/jobs.yaml`), the provider (which model answers) and the runner (where and when: a schedule in CI, a timer, a manual run).
- A provider is a command on the `PATH` of the runner. The answer `maintain_provider` of a project names the command; the default `none` runs no provider.
- The provider reads one JSON request on stdin: the contract version, the job, an idempotency key, `system`, `prompt`, the files of the job and the JSON Schema of the answer. It writes one JSON answer on stdout that matches the schema.
- The answer is a list of edits. An edit is a path and the whole new content of the file, or a deletion.
- Exit codes: `0` answer written, `75` not available yet (the same request is repeated later with the same key), any other code an error.
- A provider never touches the repository, git or GitHub. The core of docustand selects the files, validates the answer, applies only edits inside the paths of the job, runs `mise run check`, commits through the hooks and opens a pull request.
- The template holds the contract and its documentation, and no provider of a particular service. A provider lives with its owner, is installed on the runners and machines that run jobs, and keeps its credentials there.
- Jobs, the answers `maintain_adapter` and `maintain_schedule` with defaults `none` and `off`, and the pull request as the end of every job stay as in ADR 0035. No job merges or pushes to a protected branch.
- The `manual` adapter with an agent command that edits the tree stays for a local run.
- Without a provider, maintenance jobs do not run; every other part of the standard works.

## Rejected

- CLI `llm` (0.38 of 2026-11-17, Apache-2.0, 15 dependencies): one maintainer; a synchronous call without a queued task.
- Proxy `litellm` (1.111.1 of 2026-11-29, MIT, 121 dependencies): a synchronous call; the dependencies outweigh a contract of one command.
- One CI action with an agent: an API key per repository; ties every project to one vendor.
- Providers of particular services in the template: they publish the design of private services and grow the template with code that one owner uses.
- A credential of the provider as a secret of each repository: one credential per runner covers every repository on it.
- Edits as patches: a whole file is simpler to validate, and `check-size` limits file sizes.

## Consequences

- A provider is a small command in any language; the contract version changes only by a new ADR.
- A runner or machine without the named command stops a job with an error that names the missing provider.
- A job sends only files inside its paths; a file over the size limit of a request is left out, and the job reports it.
- The answer of a queued provider arrives on a later run, so a CI runner does not wait for the model.
