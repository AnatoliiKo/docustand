"""`provide` of `mise run maintain`: the request, the provider answer and its limits (ADR 0039)."""

import json
import re

import pytest

JOB = "docs-drift"
DOC = "docs/architecture.md"
PROVIDER = "test-provider"
PROVIDER_STUB = """#!/usr/bin/env python3
import json, os, sys
stub = os.environ["STUB_DIR"]
request = sys.stdin.read()
open(os.path.join(stub, "request.json"), "w").write(request)
open(os.path.join(stub, "provider-cwd.txt"), "w").write(os.getcwd())
plan = json.load(open(os.path.join(stub, "provider.json")))
if plan.get("touch"):
    open(plan["touch"], "a").write("changed by the provider\\n")
print(plan.get("stdout", ""))
sys.exit(plan.get("code", 0))
"""


def out(result) -> str:
    return result.stdout + result.stderr


def commits(w) -> int:
    return int(w.git("rev-list", "--count", "origin/main..HEAD").strip())


@pytest.fixture
def provided(world):
    """A project whose `maintain_provider` is a stub that answers with `answer(...)`."""

    def _provided(provider: str = PROVIDER, install: bool = True):
        w = world(maintain_provider=provider)
        if install:
            path = w.stub / "bin" / provider
            path.write_text(PROVIDER_STUB)
            path.chmod(0o755)
        return w

    return _provided


def answer(w, edits=None, *, code: int = 0, stdout: str | None = None, touch: str | None = None) -> None:
    text = stdout if stdout is not None else json.dumps({"edits": edits or []})
    (w.stub / "provider.json").write_text(json.dumps({"code": code, "stdout": text, "touch": touch}))


def request(w) -> dict:
    return json.loads((w.stub / "request.json").read_text())


def provide(w):
    return w.maintain("provide", JOB, "--local")


def test_provide_applies_the_edits_and_commits(provided):
    w = provided()
    new = (w.root / DOC).read_text() + "\nOne more fact.\n"
    answer(w, [{"path": DOC, "content": new}])

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert commits(w) == 1
    assert w.git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").split() == [DOC]
    assert (w.root / DOC).read_text() == new
    assert "mise run check" in w.log
    assert "gh pr create" not in w.log


def test_provide_sends_the_contract_files_key_and_schema(provided):
    w = provided()
    answer(w, [])

    result = provide(w)

    assert result.returncode == 0, out(result)
    sent = request(w)
    assert set(sent) == {"contract", "job", "key", "system", "prompt", "files", "schema"}
    assert sent["contract"] == 1 and sent["job"] == JOB
    paths = [f["path"] for f in sent["files"]]
    assert DOC in paths
    assert all(p.endswith(".md") for p in paths)
    assert "AGENTS.md" not in paths and "docs/tasks.md" not in paths
    assert next(f["content"] for f in sent["files"] if f["path"] == DOC) == (w.root / DOC).read_text()
    assert re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", sent["key"])
    assert sent["key"].endswith(":" + JOB + ":" + w.git("rev-parse", "origin/main").strip()[:12])
    assert sent["schema"]["required"] == ["edits"]
    assert "## Allowed paths" in sent["prompt"]
    assert (w.stub / "provider-cwd.txt").read_text() != str(w.root)
    assert "no changes" in result.stdout and commits(w) == 0


def test_provide_repeats_the_same_key_for_the_same_base(provided):
    w = provided()
    answer(w, code=75)

    first = provide(w)
    key = request(w)["key"]
    second = provide(w)

    assert first.returncode == 75 and second.returncode == 75, out(first) + out(second)
    assert request(w)["key"] == key
    assert "no answer yet" in first.stdout
    assert commits(w) == 0 and not w.git("status", "--porcelain").strip()
    assert "mise run check" not in w.log


@pytest.mark.parametrize(
    "path, reason",
    [
        ("src/app.py", "outside the paths of the job"),
        ("AGENTS.md", "excluded from the job"),
        ("../outside.md", "not a plain relative path"),
        ("/tmp/abs.md", "not a plain relative path"),
        ("docs/./x.md", "not a plain relative path"),
        (".git/config.md", "not a plain relative path"),
    ],
)
def test_provide_rejects_edits_outside_the_job(provided, path, reason):
    w = provided()
    before = (w.root / DOC).read_text()
    answer(w, [{"path": DOC, "content": before + "x\n"}, {"path": path, "content": "x\n"}])

    result = provide(w)

    assert result.returncode == 1, out(result)
    assert reason in out(result)
    assert (w.root / DOC).read_text() == before
    assert not w.git("status", "--porcelain").strip()
    assert commits(w) == 0 and "mise run check" not in w.log


@pytest.mark.parametrize(
    "stdout, message",
    [
        ("not json", "printed no JSON"),
        (json.dumps({"edits": {}}), "exactly one key `edits`"),
        (json.dumps({"edits": [], "note": "x"}), "exactly one key `edits`"),
        (json.dumps({"edits": [{"path": DOC}]}), "does not match the schema"),
        (json.dumps({"edits": [{"path": DOC, "content": "x", "delete": True}]}), "does not match the schema"),
        (json.dumps({"edits": [{"path": DOC, "delete": False}]}), "does not match the schema"),
    ],
)
def test_provide_rejects_an_answer_outside_the_schema(provided, stdout, message):
    w = provided()
    answer(w, stdout=stdout)

    result = provide(w)

    assert result.returncode == 1, out(result)
    assert message in out(result)
    assert commits(w) == 0 and not w.git("status", "--porcelain").strip()


def test_provide_deletes_a_file_of_the_job(provided):
    w = provided()
    w.write("docs/old.md", "# Old\n")
    w.commit_base("docs: add old")
    answer(w, [{"path": "docs/old.md", "delete": True}])

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert not (w.root / "docs/old.md").exists()
    assert "docs/old.md" in w.git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD")


def test_provide_fails_when_the_provider_fails(provided):
    w = provided()
    answer(w, code=3)

    result = provide(w)

    assert result.returncode == 1
    assert "failed with code 3" in out(result)
    assert commits(w) == 0


def test_provide_rejects_a_provider_that_changes_the_tree(provided):
    w = provided()
    answer(w, [], touch=str(w.root / DOC))

    result = provide(w)

    assert result.returncode == 1
    assert "work tree changed" in out(result)
    assert commits(w) == 0 and "mise run check" not in w.log


def test_provide_needs_a_provider_answer(world):
    w = world()

    result = provide(w)

    assert result.returncode == 1
    assert "`maintain_provider` is `none`" in out(result)


def test_provide_names_a_provider_missing_from_the_path(provided):
    w = provided("absent-provider", install=False)

    result = provide(w)

    assert result.returncode == 1
    assert "provider `absent-provider` is not on the PATH" in out(result)


def test_provide_takes_the_provider_from_the_base_commit(provided):
    w = provided()
    text = (w.root / ".repo.yaml").read_text().replace(f"maintain_provider: {PROVIDER}", "maintain_provider: other")
    answer(w, [])
    w.git("checkout", "-q", "-b", "feature")
    (w.root / ".repo.yaml").write_text(text)
    w.git("commit", "-qam", "chore: switch provider")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert request(w)["job"] == JOB


def test_provide_takes_no_agent_command(provided):
    w = provided()

    result = w.maintain("provide", JOB, "--local", "--", "echo")

    assert result.returncode == 1
    assert "usage" in result.stderr
