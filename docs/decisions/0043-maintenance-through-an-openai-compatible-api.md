# 0043. Maintenance through an OpenAI-compatible API

Date: 2026-11-30
Status: superseded by ADR 0045
Supersedes: [ADR 0039](0039-model-provider-contract.md)
Supersedes: [ADR 0040](0040-maintenance-workflow.md)

## Context

[ADR 0039](0039-model-provider-contract.md) made the provider a command on the runner with a request format of docustand. A provider of a queue service then had to know that format, so the service learned the logic of docustand.

The first run of `docs-drift` on `cinema-ops` sent only the 6 files the job may change and no code; the model answered with no edits. Documents describe code, so the model needs the code it is compared with. The code of `cinema-ops` is 2.5 MB without tests, more than one request holds.

Model services, local servers and queue services with a model behind them accept the Chat Completions format of OpenAI with a JSON Schema of the answer.

## Decision

- The answer `maintain_provider` is `none` or `openai`. With `openai`, `provide` sends one Chat Completions request to the OpenAI-compatible API of the runner and applies the edits of its answer.
- The environment of the runner holds `MAINTAIN_API_URL`, `MAINTAIN_API_KEY` and `MAINTAIN_MODEL`. The workflow passes no credentials.
- The core of docustand builds the whole request: the instruction, the files of the job, read-only context and the list of tracked paths. Context is the tracked files that the files of the job name in backticks; a named folder stands for its files. A size limit leaves files out and names them.
- The answer follows a strict JSON Schema: a list of edits, each a path with the whole new content or a deletion. `provide` applies only edits inside the paths of the job, runs `mise run check` and opens a pull request.
- The request carries an idempotency key of the job and the base commit.
- The official Python package `openai` is the client: 3.60.0 of 2026-11-26, Apache-2.0, 2.4 MB, 13 dependencies.
- `standard-maintain.yml` stays as ADR 0040 sets it, with three changes: the run waits for the answer up to 90 min, an error of the API fails the run, and the next run repeats the job.
- The template names no service. The API behind the URL is the owner's choice.

## Rejected

- A provider command with a request format of docustand (ADR 0039): a service behind it learns the format of docustand.
- CLI `llm` (0.38 of 2026-11-17, Apache-2.0, 28 dependencies): one maintainer; a plugin system the job does not use.
- Proxy `litellm` (1.111.1 of 2026-11-29, MIT, 46.5 MB, 59 dependencies): its weight serves many providers; one compatible API is enough.
- A client of docustand written on the standard library: a client of an external API comes from a maintained package.
- All code of the repository in the request: 2.5 MB of `cinema-ops` exceeds the request.
- A model that asks for files in several rounds: more state and rounds than the first version needs.
- Exit code `75` for an answer that comes later: a Chat Completions request holds until the answer, and a queue behind the API waits there.

## Consequences

- One project setting and three variables of the runner choose any compatible service.
- Code that the files of the job do not name stays outside the request.
- A service that is down fails the run; the next run repeats it.
