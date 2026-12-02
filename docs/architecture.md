# docustand: architecture

## Parts

| Part | Responsibility |
|---|---|
| `copier.yml`, `template/` | Copier template: questions, answers file `.repo.yaml`, files rendered into a project |
| `scripts/merge_existing.py` | Lists conflicts and merges the `.gitignore` block when the template meets an existing repository |
| `profiles/` | Stack profiles that `repo-init` reads to choose checks and answers |
| Plugin (`.claude-plugin/`, `skills/`, `agents/`) | Claude Code plugin and marketplace manifests; skills `repo-init`, `project-docs`, `quality-gates`, `pr-ready`; agents `inventory`, `reviewer` |
| `tests/` | Unit tests render the template and run the check scripts; `tests/integration/` runs `hk` in a rendered repository |
| `docs/decisions/` | ADRs of the standard |
| `mise.toml`, `.github/renovate.json` | docustand's own tools and Renovate settings; `.github/renovate.json` extends the template file, see `overrides` in `.repo.yaml` |

## Data flows

`repo-init` to detachment:

1. `repo-init` inspects the repository and prepares answers.
2. `copier copy` renders `template/` into the project and writes `.repo.yaml`.
3. For an existing repository, `merge_existing.py conflicts` lists files that differ, then `merge` appends the missing `.gitignore` lines.
4. `mise install` installs the tools and the git hooks of `.config/hk.pkl`.
5. Renovate raises a pull request that changes `_commit` in `.repo.yaml`, and `copier update -a .repo.yaml` brings the template files up to date.
6. Detachment removes `_src_path` and `_commit` from `.repo.yaml`, the plugin from `.claude/settings.json` and the docustand lines from `AGENTS.md`; the rendered files stay and work without docustand.

Maintenance jobs, when `maintain_adapter` is not `none` (ADR 0045):

1. An adapter in `.maintain/<adapter>/` calls `mise run maintain -- run <job>`; `start` creates `maintain/<job>` from the fresh default branch.
2. The agent command reads the instruction of `.maintain/jobs/<job>.md` on stdin and edits files. `provide <job>` instead sends the instruction, `AGENTS.md`, the job files that the `files` key of the job picks (ADR 0047), one context and the tracked paths to the OpenAI-compatible API of the runner: the files they name, or the code diff since the last checked commit and applies its whole-file edits inside the job paths. A stored answer of the same request replaces a new request (ADR 0044).
3. `publish` reads the job limits and the protected paths from the base commit, checks every changed path before it runs any code of the tree, runs `mise run check` and commits through the hooks.
4. `publish` pushes only `maintain/<job>` and opens a pull request; the owner merges it.

With a provider, `standard-maintain.yml` runs `provide` on the runner by hand or by `maintain_schedule`; the report GitHub App opens the pull request, and the runner holds the URL, key and model of the API (ADR 0045).

The scheduled `standard-report` workflow of a project reads the repository and opens or updates the `report` pull request through the report GitHub App; the app bot signs the commit, and a run without findings closes the open pull request. GitHub starts a scheduled run late under load: the `cinema-ops` report due on 2026-12-01 at 06:17 UTC started on 2026-12-02 at 02:33 UTC.

## External services

| Service | Use |
|---|---|
| GitHub | Hosting, Actions, pull requests |
| Renovate GitHub App | Raises pull requests that update `_commit` and tool versions |
| Report GitHub App | Posts the scheduled report of a project |

## Data model

The data of a project is `.repo.yaml`, validated against `.github/repo.schema.json`. docustand stores no other data.

## Glossary

| Term | Meaning |
|---|---|
| Standard | The set of files and checks that `template/` renders |
| Level | `base` or `full`; only `base` is supported |
| Answers file | `.repo.yaml`, written by Copier |
| Override | An entry `{file, reason}` in `.repo.yaml` for a local deviation from a standard file |
| Detach | Removing the link to the template while keeping the files |

## Methodology

No architectural methodology is set.
