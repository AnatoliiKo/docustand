"""`standard-maintain.yml`: maintenance jobs through the provider on the runner (ADR 0039)."""

import subprocess

import pytest
import yaml

WORKFLOW = ".github/workflows/standard-maintain.yml"
PROVIDER = {"maintain_adapter": "manual", "maintain_provider": "openai"}


def workflow(dest) -> dict:
    return yaml.safe_load((dest / WORKFLOW).read_text())


def steps(dest) -> list[dict]:
    return workflow(dest)["jobs"]["maintain"]["steps"]


def maintain_step(dest) -> dict:
    return next(s for s in steps(dest) if "run" in s)


@pytest.mark.parametrize("data", [{}, {"maintain_adapter": "manual"}])
def test_no_workflow_without_a_provider(render, tmp_path, data):
    dest = render(tmp_path, project_name="demo", **data)

    assert not (dest / WORKFLOW).exists()


def test_workflow_runs_a_chosen_job_by_hand(render, tmp_path):
    dest = render(tmp_path, project_name="demo", **PROVIDER)

    data = workflow(dest)
    on = data[True]
    assert set(on) == {"workflow_dispatch"}
    assert on["workflow_dispatch"]["inputs"]["job"]["options"] == ["docs-drift", "baseline-burndown", "dead-code"]
    assert data["permissions"] == {"contents": "read"}
    assert data["jobs"]["maintain"]["strategy"]["max-parallel"] == 1
    assert data["jobs"]["maintain"]["timeout-minutes"] == 90
    assert "MAINTAIN_API_URL" in (dest / WORKFLOW).read_text().splitlines()[1]


@pytest.mark.parametrize("schedule, cron", [("weekly", "41 3 * * 2"), ("monthly", "41 3 1 * *")])
def test_schedule_answer_adds_a_cron(render, tmp_path, schedule, cron):
    dest = render(tmp_path, project_name="demo", maintain_schedule=schedule, **PROVIDER)

    on = workflow(dest)[True]
    assert on["schedule"] == [{"cron": cron}]
    assert "workflow_dispatch" in on


def test_app_token_pushes_and_opens_the_pull_request(render, tmp_path):
    dest = render(tmp_path, project_name="demo", **PROVIDER)

    app = next(s for s in steps(dest) if s.get("id") == "app")
    assert app["uses"].startswith("actions/create-github-app-token@")
    assert app["with"] == {"client-id": "${{ secrets.REPORT_APP_CLIENT_ID }}",
                           "private-key": "${{ secrets.REPORT_APP_PRIVATE_KEY }}",
                           "permission-contents": "write", "permission-pull-requests": "write"}
    checkout = steps(dest)[0]
    assert checkout["with"]["persist-credentials"] is False
    env = maintain_step(dest)["env"]
    assert env["GH_TOKEN"] == "${{ steps.app.outputs.token }}"
    # The credentials of the provider stay on the runner (ADR 0039).
    assert [k for k in env if k not in {"GH_TOKEN", "APP_SLUG", "JOB", "CONTEXT"}] == []
    assert (dest / WORKFLOW).read_text().count("secrets.") == 2
    assert "gh auth setup-git" in maintain_step(dest)["run"]


def test_self_hosted_runner_and_typescript_heap(render, tmp_path):
    dest = render(tmp_path, project_name="demo", ci_runner="vm-docker", stack=["typescript"], **PROVIDER)

    assert workflow(dest)["jobs"]["maintain"]["runs-on"] == ["self-hosted", "vm-docker"]
    mise = next(s for s in steps(dest) if s.get("uses", "").startswith("jdx/mise-action@"))
    assert mise["with"] == {"cache": False}
    assert maintain_step(dest)["env"]["NODE_OPTIONS"] == "--max-old-space-size=4096"


@pytest.mark.parametrize("code", [0, 3])
def test_run_step_sets_the_bot_and_passes_the_code_of_provide(render, tmp_path, code):
    dest = render(tmp_path, project_name="demo", **PROVIDER)
    stub = tmp_path / "bin"
    stub.mkdir()
    for name, body in (("mise", f"echo \"mise $*\" >> {tmp_path}/log; exit {code}"),
                       ("gh", f"echo \"gh $*\" >> {tmp_path}/log; echo 42"),
                       ("git", f"echo \"git $*\" >> {tmp_path}/log")):
        (stub / name).write_text(f"#!/bin/sh\n{body}\n")
        (stub / name).chmod(0o755)

    result = subprocess.run(["bash", "-e", "-c", maintain_step(dest)["run"]], capture_output=True, text=True,
                            env={"PATH": f"{stub}:/usr/bin:/bin", "APP_SLUG": "repo-bot", "JOB": "docs-drift",
                                 "CONTEXT": "changes"})

    assert result.returncode == code, result.stdout + result.stderr
    log = (tmp_path / "log").read_text()
    assert "mise run maintain -- provide docs-drift --context changes" in log
    assert "git config user.email 42+repo-bot[bot]@users.noreply.github.com" in log
    assert "gh api /users/repo-bot[bot] --jq .id" in log


def test_copier_rejects_a_provider_without_an_adapter(render, tmp_path):
    result = render(tmp_path, check=False, project_name="demo", maintain_provider="openai")

    assert result.returncode != 0
    assert "maintain_provider needs maintain_adapter" in result.stdout + result.stderr


def test_cache_keeps_the_answer_around_the_run_step(render, tmp_path):
    dest = render(tmp_path, project_name="demo", **PROVIDER)

    names = [s.get("uses", "").split("@")[0] or s.get("name") for s in steps(dest)]
    restore, run, save = (names.index(n) for n in ("actions/cache/restore", maintain_step(dest)["name"],
                                                   "actions/cache/save"))
    assert restore < run < save
    restored, saved = steps(dest)[restore], steps(dest)[save]
    paths = [".git/maintain-answer-${{ matrix.job }}.json", ".git/maintain-checked-${{ matrix.job }}"]
    assert restored["with"]["path"].splitlines() == saved["with"]["path"].splitlines() == paths
    assert saved["if"] == "always()"
    assert saved["with"]["key"] == restored["with"]["key"]
    assert saved["with"]["key"].startswith(restored["with"]["restore-keys"])
    assert "${{ github.run_id }}" in saved["with"]["key"]


def test_scheduled_run_reads_the_changes_and_a_manual_run_chooses(render, tmp_path):
    dest = render(tmp_path, project_name="demo", maintain_schedule="weekly", **PROVIDER)

    inputs = workflow(dest)[True]["workflow_dispatch"]["inputs"]
    assert inputs["context"]["options"] == ["changes", "named"]
    assert maintain_step(dest)["env"]["CONTEXT"] == "${{ inputs.context || 'changes' }}"
