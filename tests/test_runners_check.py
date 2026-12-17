"""`check-runners`: a private repository spends no GitHub Actions minutes (ADR 0049)."""
import json
import os
import subprocess
from pathlib import Path

import pytest

from conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "template" / ".mise" / "tasks" / "check-runners"
MANUAL_IF = "    if: github.event_name == 'workflow_dispatch'\n"


def workflow(runs_on: str, on: str = "[push]", job: str = "") -> str:
    return f"name: ci\non: {on}\njobs:\n  build:\n{job}    runs-on: {runs_on}\n    steps:\n      - run: 'true'\n"


@pytest.fixture
def check(tmp_path, git_repo, monkeypatch):
    """Callable `check(text, private=True, owner="someone") -> (code, output)`; `private=None` is unknown."""
    stub = tmp_path / "bin"
    stub.mkdir()
    gh = stub / "gh"
    gh.write_text('#!/bin/sh\n[ -n "$GH_PRIVATE" ] || exit 1\necho "$GH_PRIVATE"\n')
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub}{os.pathsep}{os.environ['PATH']}")
    for name in ("GITHUB_EVENT_PATH", "GH_PRIVATE"):
        monkeypatch.delenv(name, raising=False)

    def _check(text: str, private: bool | None = True, owner: str | None = "someone",
               url: str | None = None) -> tuple[int, str]:
        repo = git_repo(tmp_path / "repo")
        if owner:
            url = url or f"https://github.com/{owner}/demo.git"
            subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", url], check=True)
        if private is not None:
            monkeypatch.setenv("GH_PRIVATE", str(private).lower())
        path = repo / ".github" / "workflows" / "ci.yml"
        path.parent.mkdir(parents=True)
        path.write_text(text)
        result = subprocess.run(["uv", "run", "--quiet", "--script", str(SCRIPT)], cwd=repo,
                                capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    return _check


@pytest.mark.parametrize("runs_on", ["ubuntu-latest", "windows-2025", "macos-15", "[ubuntu-24.04]",
                                     "{ labels: ubuntu-latest }", "\"${{ 'ubuntu-latest' }}\""])
def test_github_runner_of_a_private_repository_fails(check, runs_on):
    code, out = check(workflow(runs_on))

    assert code == 1
    assert out.startswith(".github/workflows/ci.yml:5: job `build` runs on the GitHub runner `")


def test_matrix_runner_fails(check):
    job = "    strategy:\n      matrix:\n        os: [vm-docker, windows-latest]\n"

    code, out = check(workflow("${{ matrix.os }}", job=job))

    assert code == 1
    assert "`windows-latest`" in out


@pytest.mark.parametrize("runs_on", ["[self-hosted, vm-docker]", "mailshep", "[self-hosted, windows-latest]",
                                     "my-ubuntu-runner", "vm-macos-1"])
def test_own_runner_passes(check, runs_on):
    assert check(workflow(runs_on)) == (0, "")


@pytest.mark.parametrize("text", [
    workflow("windows-latest", on="workflow_dispatch"),
    workflow("macos-15", on="{ workflow_dispatch: null }"),
    workflow("windows-latest", on="[push, workflow_dispatch]", job=MANUAL_IF),
    workflow("windows-latest", job="    if: ${{ always() && github.event_name == 'workflow_dispatch' }}\n"),
])
def test_manual_windows_and_macos_jobs_pass(check, text):
    assert check(text) == (0, "")


@pytest.mark.parametrize("text", [
    workflow("ubuntu-latest", on="workflow_dispatch"),
    workflow("windows-latest", on="[push, workflow_dispatch]"),
    workflow("windows-latest", job="    if: github.event_name == 'workflow_dispatch' || github.ref == 'x'\n"),
    workflow("windows-latest", job="    if: github.event_name != 'workflow_dispatch'\n"),
])
def test_other_jobs_are_not_manual(check, text):
    assert check(text)[0] == 1


def test_public_repository_passes(check):
    assert check(workflow("ubuntu-latest"), private=False) == (0, "")


def test_santasy_app_passes(check):
    assert check(workflow("ubuntu-latest"), owner="Santasy-app") == (0, "")


def test_repository_without_a_github_remote_passes(check):
    assert check(workflow("ubuntu-latest"), owner=None) == (0, "")


def test_unknown_visibility_fails(check):
    code, out = check(workflow("ubuntu-latest"), private=None)

    assert code == 1
    assert "visibility of someone/demo is unknown" in out


@pytest.mark.parametrize("full_name, code", [("someone/demo", 0), ("someone/other", 1)])
def test_actions_event_gives_the_visibility_of_its_own_repository(check, tmp_path, monkeypatch, full_name, code):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"repository": {"full_name": full_name, "private": False}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))

    assert check(workflow("ubuntu-latest"), private=None)[0] == code


@pytest.mark.parametrize("trigger", ["workflow_call", "workflow_dispatch"])
def test_default_of_a_runner_input_fails(check, trigger):
    on = f"{{ {trigger}: {{ inputs: {{ runner: {{ type: string, default: ubuntu-latest }} }} }} }}"

    code, out = check(workflow("${{ inputs.runner }}", on=on))

    assert code == 1
    assert "`ubuntu-latest`" in out


@pytest.mark.parametrize("url", ["git@github-work:someone/demo.git", "ssh://git@ssh.github.com:443/someone/demo.git"])
def test_ssh_aliases_of_github_are_checked(check, url):
    assert check(workflow("ubuntu-latest"), url=url)[0] == 1


@pytest.mark.parametrize("text", ["jobs:\n  build:\n", "- a\n"])
def test_unfinished_workflow_is_not_a_traceback(check, text):
    assert check(text) == (0, "")


def test_broken_workflow_fails(check):
    code, out = check("jobs: [\n")

    assert code == 1
    assert "invalid YAML" in out
    assert "self-hosted runner" not in out


def test_template_runs_the_check(render, tmp_path):
    dest = render(tmp_path, project_name="demo")

    assert (dest / ".mise/tasks/check-runners").stat().st_mode & 0o111
    assert '["check-runners"]' in (dest / ".config/hk.pkl").read_text()
