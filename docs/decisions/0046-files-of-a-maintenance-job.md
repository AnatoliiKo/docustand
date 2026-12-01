# 0046. Files of a maintenance job

Date: 2026-12-01
Status: superseded by ADR 0047

## Context

[ADR 0045](0045-context-of-a-maintenance-request.md) picks the context of a request; the files of the job are every path the job may change. The paths of `baseline-burndown` and `dead-code` are the whole code.

Runs on `cinema-ops` on 2026-12-01:

- Each request held 192-197 files of the job, 954 kB, and cost $4.02-4.12. The size limit left out `AGENTS.md` and the files after the first 1 MB.
- `baseline-burndown` answered without edits: the JSON baselines of `cinema-ops` hold no entries.
- `dead-code` found two unused exports. Its edit kept a JSDoc above a declaration that lost its `export`, and `check-comments` failed: the model had no rules of the repository.
- Strict `knip` (`--include exports,types --include-entry-exports`) listed 43 files, mostly public package exports, and missed both exports.

## Decision

- Every request holds `AGENTS.md` before the files of the job, read only, and the size limit counts it first.
- The key `files` of a job in `.maintain/jobs.yaml` picks the files of the job: `all`, the default, `baselines` or `changes`.
- `baselines`: the JSON baseline files with entries and the tracked files their keys name. Without entries the run asks nothing. `baseline-burndown` uses it.
- `changes`: the files changed since the checked commit of the job and the files whose relative import a removed line of the diff held. A first run takes the changes of 30 days. Without changes the run asks nothing. `dead-code` uses it.
- A job with `baselines` or `changes` sends no separate context.

## Rejected

- Candidates of `knip`: it missed the exports the model found and lists public package exports.
- A rotation over folders of the code: it reads code that did not change for months on every run.
- The whole code within 1 MB: the order of the paths, not the job, picks the files.

## Consequences

- A project without baseline entries sends no `baseline-burndown` request.
- A monthly `dead-code` request carries the code of one month of changes; an export whose last user went away in that month reaches the model through the removed import.
- Dead code older than the first window stays until a change touches it or a run takes `all`.
