# 0044. Stored answer of maintenance

Date: 2026-11-30
Status: accepted

## Context

[ADR 0043](0043-maintenance-through-an-openai-compatible-api.md) sends one request per run and repeats the job in the next run. `provide` runs `mise run check` after the edits of the answer, and the hooks of the commit and the push run the checks again.

Two `docs-drift` runs of `cinema-ops` on 2026-11-30 got valid answers and failed in `mise run check` on tests that outlasted their timeouts on a loaded runner. Each answer was lost. The first answer cost $5.47 by the report of the model service.

The request carries an idempotency key. An OpenAI-compatible API does not have to answer a repeated key with the stored answer: the Manifold gateway answers `409`.

## Decision

- `provide` stores a valid answer in `.git/maintain-answer-<job>.json` with a key of the idempotency key, the model and a SHA-256 prefix of the request.
- A run whose key matches the stored key applies the stored answer and does not ask the API. The answer passes the same schema and path checks as a new one.
- `standard-maintain.yml` restores the file from the GitHub Actions cache before `provide` and saves it after `provide`, also after a failed run. The cache comes from `actions/cache` 6.1.0 of 2026-06-26, MIT, maintained by GitHub.

## Rejected

- A draft pull request after a failed check: the push runs the same checks in its hook, and the hooks are never skipped.
- The idempotency key alone: a service may refuse a repeated key or answer it with a new request.
- An artifact of the run: a later run reads an artifact of another run only through the API with a token, the cache needs no code.
- A retry of the failed check inside `provide`: it hides a flaky check, and the check stays the owner's to fix.

## Consequences

- A rerun after a failed check costs no second answer while the base commit, the model and the request stay the same.
- The cache holds the answer, the content of the job files, for the retention of the GitHub Actions cache; users with access to Actions of the repository can read it.
- A new base commit or another model asks the API again.
