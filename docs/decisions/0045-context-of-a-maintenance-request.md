# 0045. Context of a maintenance request

Date: 2026-12-01
Status: accepted
Supersedes: [ADR 0043](0043-maintenance-through-an-openai-compatible-api.md)

## Context

[ADR 0043](0043-maintenance-through-an-openai-compatible-api.md) sends the files that the files of the job name and expands a named folder into all its files, up to 1 MB. The documents of `cinema-ops` name whole applications, so 1 406 files asked for the context: the first 143 of them filled 1 MB with test mail samples and ADRs, and 1 263 files, most of the code, were left out.

Probes on 2026-11-30 against the same base commits, model `claude-maintain`:

| Context | Request | Cost | Edits |
|---|---|---|---|
| Folders expanded (ADR 0043) | 1 071 kB | $5.31 | 1, not needed |
| Named files and folder entries | 238 kB | $1.09 | 1, correct, missed by the full request |
| Code diff of a quiet week | 225 kB | $0.85 | 0 |
| Code diff of a week that renamed UI phrases | 489 kB | $1.81 | 2 correct of 4 known |

The diff finds new drift but not drift older than its start. The named context finds old drift but not code that the documents do not name.

## Decision

- The answer `maintain_provider` is `none` or `openai`. With `openai`, `provide` sends one Chat Completions request to the OpenAI-compatible API of the runner and applies the edits of its answer.
- The environment of the runner holds `MAINTAIN_API_URL`, `MAINTAIN_API_KEY` and `MAINTAIN_MODEL`. The workflow passes no credentials.
- The request holds the instruction, the files of the job, one context and the list of tracked paths.
- `provide --context named`: the files that the files of the job name in backticks, whole. A named folder gives its entry files (`README.md`, `package.json`, `index.ts`, `main.ts` and the like, also under `src/`); a folder of at most 5 files gives all of them.
- `provide --context changes`: the commits and the code diff since the base commit of the last finished run of the job. A diff that removes a string the files of the job quote comes first; diffs over 300 kB are listed by path. Without a checked commit the run takes the named context; without code changes it asks nothing.
- Both contexts leave out tests, fixtures, snapshots and lock files. A size limit leaves files out and names them.
- The answer follows a strict JSON Schema: a list of edits, each a path with the whole new content or a deletion. `provide` applies only edits inside the paths of the job, runs `mise run check` and opens a pull request.
- The request carries an idempotency key of the job, the context and the base commit.
- The official Python package `openai` is the client: 3.60.0 of 2026-11-26, Apache-2.0, 2.4 MB, 13 dependencies.
- `standard-maintain.yml` runs the changes context on schedule; a manual run chooses the context. The cache of [ADR 0044](0044-stored-answer-of-maintenance.md) keeps the checked commit next to the answer. The run waits for the answer up to 90 min; an error of the API fails the run, and the next run repeats it.
- The template names no service. The API behind the URL is the owner's choice.

## Rejected

- Expanded folders of ADR 0043: the order of the names, not their use, picks the context.
- The diff alone: drift older than the first checked commit stays.
- A model that asks for files in several rounds: two requests per run; the two contexts cover the probes without it.
- A provider command with a request format of docustand (ADR 0039): a service behind it learns the format of docustand.
- CLI `llm` (0.38 of 2026-11-17, Apache-2.0, 28 dependencies) and proxy `litellm` (1.111.1 of 2026-11-29, MIT, 59 dependencies): one compatible API is enough.

## Consequences

- A scheduled run costs a diff of one period; a week of `cinema-ops` is 117 kB of code diff.
- A month of active work exceeds the diff limit; the paths over it reach the model by name only.
- A manual `named` run finds drift older than the checked commit.
- A lost cache starts the next run with the named context.
