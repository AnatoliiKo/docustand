# 0041. Task conformance in pr-ready

Date: 2026-11-30
Status: accepted

## Context

- The agent `reviewer` checks that a diff does what `Goal` and `Done when` state, and gives no verdict per condition.
- A task of docustand takes several pull requests; `Stopped at` and `Next` are updated by hand after each one.
- Spec Kit compares a branch with its specification in the command `converge` and repeats it until nothing is left.

## Decision

- `reviewer` splits `Done when` at each semicolon and returns a verdict with evidence for each condition: `met`, `not met`, `contradicts` or `outside the diff`.
- `not met` is remaining work and not a finding; `contradicts` and a change outside `Goal` are blocking findings.
- `pr-ready` drafts the edit of `docs/tasks.md` from both reviewer tables and commits it after the owner's yes.
- `Goal` and `Done when` change only on the owner's words.
- The verdicts are advice for the owner, as in ADR 0029: no gate blocks a pull request on them.

## Rejected

- A CI gate on a verdict of the model: ADR 0029 keeps model findings out of gates.
- A loop until every condition is met, as in Spec Kit: the number of runs is unbounded; the remaining work goes to `Next`.
- `pr-ready` names the conditions that the branch targets: the reviewer would get the intent of the author.
- A checklist line for changes outside `Goal` in the template: the rule lives in `reviewer` until the pilot log shows such findings.
- The edit of `docs/tasks.md` by `reviewer`: the agent stays read-only.

## Consequences

- The change is in the plugin; the template and `AGENTS.md` of projects stay the same.
- A detached repository loses the table together with the plugin.
- A `met` verdict without evidence can delete a task early; the owner's yes limits it, and the acceptance on `cinema-ops` counts rejected `met` verdicts in `docs/pilot-log.md` of docustand.
