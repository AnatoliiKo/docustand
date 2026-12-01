# 0047. Files of a maintenance job by removed imports

Date: 2026-12-01
Status: accepted
Supersedes: [ADR 0046](0046-files-of-a-maintenance-job.md)

## Context

[ADR 0046](0046-files-of-a-maintenance-job.md) gave `dead-code` the files changed since the checked commit and the files whose import the diff removed. The first run on `cinema-ops` took 30 days of changes: 266 files, 965 kB, $3.89, and no edit. A month of `cinema-ops` changes most of its server and agent code.

Three `dead-code` runs on `cinema-ops` cost $8.2 and found two unused exports: a type re-export and an export of a test helper. `knip` runs in `mise run check` on every commit and finds unused files, dependencies and exports of modules; the model adds what `knip` leaves out, such as entry points and test files.

## Decision

- Every request holds `AGENTS.md` before the files of the job, read only, and the size limit counts it first.
- The key `files` of a job in `.maintain/jobs.yaml` picks the files of the job: `all`, the default, `baselines`, `changes` or `imports`.
- `baselines`: the JSON baseline files with entries and the tracked files their keys name. Without entries the run asks nothing. `baseline-burndown` uses it.
- `changes`: the files changed since the checked commit of the job and the files whose relative import a removed line of the diff held.
- `imports`: only the files whose relative import a removed line of the diff since the checked commit held, with those lines as read-only context. Without such a file the run asks nothing. `dead-code` uses it.
- `changes` and `imports` take the changes of 30 days on a first run.
- A job with `baselines` or `changes` sends no separate context.

## Rejected

- `changes` for `dead-code`: a month of an active project fills the request with code that `knip` already checks.
- A size limit with priorities over `changes`: the model reads part of the changed code at random size order, and `knip` covers that code.
- Candidates of `knip`: it missed the exports the model found and lists public package exports.
- Turning `dead-code` off where `knip` runs: an export whose last user went away in an entry point or a test file stays.

## Consequences

- A `dead-code` request carries only modules that lost an importer; a month without such a change sends no request.
- New unused exports in changed files are the work of `knip`, not of `dead-code`.
- A project without baseline entries sends no `baseline-burndown` request.
