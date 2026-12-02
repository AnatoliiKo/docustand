# 0048. CI runner of the template

Date: 2026-12-02
Status: accepted
Supersedes: [ADR 0036](0036-self-hosted-ci-runners.md)

## Context

[ADR 0036](0036-self-hosted-ci-runners.md) holds two kinds of facts: the rule of the template for the runner of CI jobs, and the host, limits, image and token of the runners of one site. The standard is rendered into repositories of other owners and sites. The site facts change with the hardware of the site, and each change of them would need a new ADR of the standard.

GitHub-hosted runners of private repositories cost Actions minutes beyond the included compute. Public repositories use GitHub-hosted Linux runners at no cost. A self-hosted runner of a public repository runs code of any outside pull request.

## Decision

- The template answer `ci_runner` sets `runs-on` of `standard-ci` and `standard-report`; the default is `ubuntu-latest`.
- A label that starts with `ubuntu-` is a GitHub-hosted runner. Any other label is self-hosted and renders `[self-hosted, <label>]`.
- A public repository never uses a self-hosted runner. `docustand` stays on GitHub-hosted runners.
- Windows jobs and jobs that build Docker images stay on GitHub-hosted runners. macOS checks follow [ADR 0037](0037-macos-checks-in-pre-push.md).
- The standard records no runner host, image, resource limit or registration token. The owner of the infrastructure that runs the self-hosted runners records them in the notes of that infrastructure, with the expiry date of the token.

## Rejected

- Keep the site facts in the standard: every repository of the standard then carries the hardware of one site, and a change of the site needs an ADR of the standard.
- One `docs/access.md` row of the runner token in each repository that uses the runner: the token belongs to the runner host, and several rows of one token drift apart.

## Consequences

- A repository with a self-hosted label depends on runners that the standard does not describe; its owner finds their setup in the infrastructure notes.
- The template stays the same: `ci_runner` and `ci_runs_on` of `copier.yml` keep their values.
- [ADR 0037](0037-macos-checks-in-pre-push.md) keeps its links to ADR 0036 as an accepted ADR; ADR 0036 points to this ADR.
