"""`provide` of `mise run maintain`: a request to an OpenAI-compatible API and its edits (ADR 0045)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

JOB = "docs-drift"
DOC = "docs/architecture.md"
MODEL = "maintain-model"
KEY = "api-key-for-tests"


class Api:
    """An OpenAI-compatible stub: records each request and answers with `reply`."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.status = 200
        self.content: str = json.dumps({"edits": []})
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                api.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                if api.status != 200:
                    answer = {"error": {"message": "stub error", "type": "server_error", "code": None}}
                else:
                    answer = {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                              "choices": [{"index": 0, "finish_reason": "stop",
                                           "message": {"role": "assistant", "content": api.content}}]}
                data = json.dumps(answer).encode()
                self.send_response(api.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def answer(self, edits=None, *, content: str | None = None, status: int = 200) -> None:
        self.content = content if content is not None else json.dumps({"edits": edits or []})
        self.status = status

    def body(self) -> dict:
        return self.requests[-1]["body"]

    def user(self) -> str:
        return next(m["content"] for m in self.body()["messages"] if m["role"] == "user")


def section(text: str, title: str):
    """The JSON of a `## title` section of the request."""
    part = text.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]
    return json.loads(part.strip())


@pytest.fixture
def api(monkeypatch):
    stub = Api()
    monkeypatch.setenv("MAINTAIN_API_URL", stub.url)
    monkeypatch.setenv("MAINTAIN_API_KEY", KEY)
    monkeypatch.setenv("MAINTAIN_MODEL", MODEL)
    yield stub
    stub.server.shutdown()


@pytest.fixture
def provided(world, api):
    return world(maintain_provider="openai")


def out(result) -> str:
    return result.stdout + result.stderr


def commits(w) -> int:
    return int(w.git("rev-list", "--count", "origin/main..HEAD").strip())


def provide(w):
    return w.maintain("provide", JOB, "--local")


def test_provide_applies_the_edits_and_commits(provided, api):
    w = provided
    new = (w.root / DOC).read_text() + "\nOne more fact.\n"
    api.answer([{"path": DOC, "content": new, "delete": False}])

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert commits(w) == 1
    assert w.git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").split() == [DOC]
    assert (w.root / DOC).read_text() == new
    assert "mise run check" in w.log


def test_provide_sends_a_chat_completion_with_the_schema_and_key(provided, api):
    w = provided

    result = provide(w)

    assert result.returncode == 0, out(result)
    request = api.requests[-1]
    assert request["path"] == "/v1/chat/completions"
    assert request["headers"]["authorization"] == f"Bearer {KEY}"
    key = request["headers"]["idempotency-key"]
    assert key.endswith(":" + JOB + ":named:" + w.git("rev-parse", "origin/main").strip()[:12])
    body = api.body()
    assert body["model"] == MODEL
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    schema = body["response_format"]["json_schema"]
    assert body["response_format"]["type"] == "json_schema" and schema["strict"] is True
    assert schema["schema"]["required"] == ["edits"]
    assert "no changes" in result.stdout and commits(w) == 0


def test_provide_sends_job_files_context_and_tree(provided, api):
    w = provided
    w.write("src/app.py", "print('app')\n")
    w.write("src/lib/util.py", "VALUE = 1\n")
    w.write("src/other.py", "print('other')\n")
    w.write(DOC, (w.root / DOC).read_text() + "\nThe entry point is `src/app.py:1`; helpers live in `src/lib/`.\n")
    w.commit_base("docs: name the code")

    result = provide(w)

    assert result.returncode == 0, out(result)
    text = api.user()
    files = {f["path"]: f["content"] for f in section(text, "Files of the job")}
    assert DOC in files and "AGENTS.md" not in files and "docs/tasks.md" not in files
    context = {f["path"]: f["content"] for f in section(text, "Context, read only")}
    assert context["src/app.py"] == "print('app')\n" and context["src/lib/util.py"] == "VALUE = 1\n"
    assert "src/other.py" not in context and DOC not in context
    tree = section(text, "Tracked paths")
    assert "src/other.py" in tree and DOC in tree
    assert "## Allowed paths" in text


def test_provide_leaves_out_context_over_the_limit(provided, api):
    w = provided
    w.write("src/big.py", "x = 1\n" * 40_000)
    w.write(DOC, (w.root / DOC).read_text() + "\nSee `src/big.py`.\n")
    w.commit_base("docs: name a big file")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert "left out of the request, over the size limit: src/big.py" in result.stdout
    assert "src/big.py" not in [f["path"] for f in section(api.user(), "Context, read only")]


def test_provide_deletes_a_file_of_the_job(provided, api):
    w = provided
    w.write("docs/old.md", "# Old\n")
    w.commit_base("docs: add old")
    api.answer([{"path": "docs/old.md", "content": None, "delete": True}])

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert not (w.root / "docs/old.md").exists()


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
def test_provide_rejects_edits_outside_the_job(provided, api, path, reason):
    w = provided
    before = (w.root / DOC).read_text()
    api.answer([{"path": DOC, "content": before + "x\n", "delete": False},
                {"path": path, "content": "x\n", "delete": False}])

    result = provide(w)

    assert result.returncode == 1, out(result)
    assert reason in out(result)
    assert (w.root / DOC).read_text() == before
    assert commits(w) == 0 and "mise run check" not in w.log


@pytest.mark.parametrize(
    "content, message",
    [
        ("not json", "is not JSON"),
        (json.dumps({"edits": {}}), "exactly one key `edits`"),
        (json.dumps({"edits": [], "note": "x"}), "exactly one key `edits`"),
        (json.dumps({"edits": [{"path": DOC, "content": None, "delete": False}]}), "does not match the schema"),
        (json.dumps({"edits": [{"path": DOC, "content": "x", "delete": True}]}), "does not match the schema"),
        (json.dumps({"edits": [{"path": DOC, "content": "x"}]}), "does not match the schema"),
    ],
)
def test_provide_rejects_an_answer_outside_the_schema(provided, api, content, message):
    w = provided
    api.answer(content=content)

    result = provide(w)

    assert result.returncode == 1, out(result)
    assert message in out(result)
    assert commits(w) == 0 and not w.git("status", "--porcelain").strip()


def test_provide_names_the_status_of_a_failed_api(provided, api, monkeypatch):
    w = provided
    api.answer(status=503)

    result = provide(w)

    assert result.returncode == 1
    assert "the API answered 503" in out(result)
    assert KEY not in out(result)
    assert commits(w) == 0


def test_provide_fails_on_an_api_it_cannot_reach(provided, api, monkeypatch):
    w = provided
    monkeypatch.setenv("MAINTAIN_API_URL", "http://127.0.0.1:1/v1")

    result = provide(w)

    assert result.returncode == 1
    assert "cannot reach the API" in out(result)


@pytest.mark.parametrize("name", ["MAINTAIN_API_URL", "MAINTAIN_API_KEY", "MAINTAIN_MODEL"])
def test_provide_names_a_missing_setting(provided, api, monkeypatch, name):
    w = provided
    monkeypatch.delenv(name)

    result = provide(w)

    assert result.returncode == 1
    assert f"{name} is not set" in out(result)
    assert api.requests == []


def test_provide_needs_a_provider_answer(world, api):
    w = world()

    result = provide(w)

    assert result.returncode == 1
    assert "`maintain_provider` is `none`" in out(result)


def test_provide_takes_the_provider_from_the_base_commit(provided, api):
    w = provided
    text = (w.root / ".repo.yaml").read_text().replace("maintain_provider: openai", "maintain_provider: none")
    w.git("checkout", "-q", "-b", "feature")
    (w.root / ".repo.yaml").write_text(text)
    w.git("commit", "-qam", "chore: drop provider")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 1


def test_provide_takes_no_agent_command(provided):
    result = provided.maintain("provide", JOB, "--local", "--", "echo")

    assert result.returncode == 1
    assert "usage" in result.stderr


def fresh_checkout(w) -> None:
    """The state of a new run of the workflow: a clean tree on `main`, `.git` kept."""
    w.git("checkout", "-q", "-f", "main")
    w.git("clean", "-qfd")
    (w.stub / "mise-fail").unlink(missing_ok=True)


def failed_once(w, api) -> str:
    """A run whose check fails after a valid answer; returns the new content of `DOC`."""
    new = (w.root / DOC).read_text() + "\nOne more fact.\n"
    api.answer([{"path": DOC, "content": new, "delete": False}])
    (w.stub / "mise-fail").write_text("")
    result = provide(w)
    assert result.returncode == 1, out(result)
    assert len(api.requests) == 1
    fresh_checkout(w)
    return new


def test_provide_takes_the_stored_answer_after_a_failed_check(provided, api):
    w = provided
    new = failed_once(w, api)
    api.answer(content="not json")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 1
    assert "the API is not asked again" in result.stdout
    assert commits(w) == 1 and (w.root / DOC).read_text() == new


def test_provide_asks_again_for_another_base(provided, api):
    w = provided
    failed_once(w, api)
    w.write("docs/new.md", "# New\n")
    w.commit_base("docs: add new")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 2


def test_provide_asks_again_for_another_model(provided, api, monkeypatch):
    w = provided
    failed_once(w, api)
    monkeypatch.setenv("MAINTAIN_MODEL", "another-model")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 2 and api.body()["model"] == "another-model"


def test_provide_asks_again_after_an_answer_outside_the_schema(provided, api):
    w = provided
    api.answer(content=json.dumps({"edits": {}}))
    assert provide(w).returncode == 1
    fresh_checkout(w)
    api.answer([])

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 2


def test_provide_asks_again_when_the_stored_answer_is_broken(provided, api):
    w = provided
    failed_once(w, api)
    path = w.git("rev-parse", "--git-path", "maintain-answer-" + JOB + ".json").strip()
    (w.root / path).write_text("{")

    result = provide(w)

    assert result.returncode == 0, out(result)
    assert len(api.requests) == 2


def context_paths(text: str) -> list[str]:
    return [f["path"] for f in section(text, "Context, read only")]


def test_named_context_takes_entry_files_of_a_large_folder(provided, api):
    w = provided
    for name in ("README.md", "package.json", "src/index.ts", "src/a.ts", "src/b.ts", "src/c.ts", "src/d.ts"):
        w.write(f"pkg/{name}", f"// {name}\n")
    w.write("small/one.py", "ONE = 1\n")
    w.write("small/test_one.py", "def test(): pass\n")
    w.write("small/fixtures/data.txt", "data\n")
    w.write(DOC, (w.root / DOC).read_text() + "\nPackages: `pkg/` and `small/`.\n")
    w.commit_base("docs: name folders")

    result = provide(w)

    assert result.returncode == 0, out(result)
    paths = context_paths(api.user())
    assert {"pkg/package.json", "pkg/src/index.ts", "small/one.py"} <= set(paths)
    assert not {"pkg/src/a.ts", "small/test_one.py", "small/fixtures/data.txt"} & set(paths)


def checked(w) -> str:
    path = w.git("rev-parse", "--git-path", "maintain-checked-" + JOB).strip()
    file = w.root / path
    return file.read_text().strip() if file.exists() else ""


def provide_changes(w):
    return w.maintain("provide", JOB, "--local", "--context", "changes")


def test_changes_without_a_checked_commit_take_the_named_context(provided, api):
    w = provided

    result = provide_changes(w)

    assert result.returncode == 0, out(result)
    assert "takes the named context" in result.stdout
    assert "## Context, read only" in api.user()
    assert checked(w) == w.git("rev-parse", "origin/main").strip()


def test_changes_send_the_diff_since_the_checked_commit(provided, api):
    w = provided
    w.write("src/app.py", "VALUE = 'old value'\n")
    w.commit_base("feat: add app")
    assert provide_changes(w).returncode == 0
    fresh_checkout(w)
    w.write("src/app.py", "VALUE = 'new value'\n")
    w.write("src/app.test.py", "assert True\n")
    w.write("pnpm-lock.yaml", "lock: 1\n")
    w.commit_base("feat: change app")

    result = provide_changes(w)

    assert result.returncode == 0, out(result)
    text = api.user()
    assert "## Context, read only" not in text and "## Code changes" in text
    assert "+VALUE = 'new value'" in text and "feat: change app" in text
    assert "src/app.test.py" not in text.split("## Tracked paths")[0]
    assert "pnpm-lock.yaml" not in text.split("## Tracked paths")[0]
    head = w.git("rev-parse", "origin/main").strip()
    assert ":changes-" in api.requests[-1]["headers"]["idempotency-key"]
    assert checked(w) == head


def test_changes_put_a_diff_that_removes_a_quoted_string_first(provided, api):
    w = provided
    w.write("src/big.py", "A = 1\n")
    w.write("src/label.py", "LABEL = 'Check for updates'\n")
    w.write(DOC, (w.root / DOC).read_text() + "\nThe button «Check for updates» checks.\n")
    w.commit_base("feat: add label")
    assert provide_changes(w).returncode == 0
    fresh_checkout(w)
    w.write("src/big.py", "A = 2\n")
    w.write("src/label.py", "LABEL = 'Check'\n" + "B = 2\n" * 50)
    w.commit_base("feat: rename the button")

    result = provide_changes(w)

    assert result.returncode == 0, out(result)
    diff = api.user().split("### Diff", 1)[1]
    # The diff of `label.py` is the larger one; only its removed quoted string puts it first.
    assert diff.index("src/label.py") < diff.index("src/big.py")


def test_changes_without_code_changes_ask_nothing(provided, api):
    w = provided
    assert provide_changes(w).returncode == 0
    fresh_checkout(w)
    w.write(DOC, (w.root / DOC).read_text() + "\nA new fact.\n")
    w.commit_base("docs: add a fact")

    result = provide_changes(w)

    assert result.returncode == 0, out(result)
    assert "no code changes since" in result.stdout
    assert len(api.requests) == 1
    assert checked(w) == w.git("rev-parse", "origin/main").strip()


def test_changes_keep_the_checked_commit_after_a_failed_check(provided, api):
    w = provided
    assert provide_changes(w).returncode == 0
    first = checked(w)
    fresh_checkout(w)
    w.write("src/app.py", "VALUE = 1\n")
    w.commit_base("feat: add app")
    api.answer([{"path": DOC, "content": (w.root / DOC).read_text() + "x\n", "delete": False}])
    (w.stub / "mise-fail").write_text("")

    result = provide_changes(w)

    assert result.returncode == 1
    assert checked(w) == first


def test_changes_ignore_a_checked_commit_outside_the_history(provided, api):
    w = provided
    path = w.root / w.git("rev-parse", "--git-path", "maintain-checked-" + JOB).strip()
    path.write_text("0" * 40 + "\n")

    result = provide_changes(w)

    assert result.returncode == 0, out(result)
    assert "takes the named context" in result.stdout


def test_provide_rejects_an_unknown_context(provided, api):
    result = provided.maintain("provide", JOB, "--local", "--context", "all")

    assert result.returncode == 1
    assert "unknown context `all`" in out(result)
    assert api.requests == []


def test_context_belongs_to_provide_only(provided):
    result = provided.maintain("start", JOB, "--local", "--context", "changes")

    assert result.returncode == 1
    assert "usage" in result.stderr


def job_files(text: str) -> list[str]:
    return [f["path"] for f in section(text, "Files of the job")]


def test_rules_of_the_repository_come_first_and_once(provided, api):
    w = provided
    w.write(DOC, (w.root / DOC).read_text() + "\nRead `AGENTS.md`.\n")
    w.commit_base("docs: name the rules")

    result = provide(w)

    assert result.returncode == 0, out(result)
    text = api.user()
    rules = section(text, "Rules of the repository, read only")
    assert [f["path"] for f in rules] == ["AGENTS.md"]
    assert text.index("## Rules of the repository") < text.index("## Files of the job")
    assert "AGENTS.md" not in context_paths(text)


def burndown(w):
    return w.maintain("provide", "baseline-burndown", "--local")


def test_burndown_without_baseline_entries_asks_nothing(provided, api):
    w = provided
    assert all(json.loads(p.read_text() or "{}") == {} for p in (w.root / ".baselines").glob("*.json"))

    result = burndown(w)

    assert result.returncode == 0, out(result)
    assert "no baseline entries; the API is not asked" in result.stdout
    assert api.requests == []


def test_burndown_sends_the_baselines_and_the_files_they_name(provided, api):
    w = provided
    w.write("src/big.py", "x = 1\n")
    w.write("src/other.py", "y = 2\n")
    w.write(".baselines/size.json", json.dumps({"src/big.py": {"lines": 900, "until": "2099-01-01"}}) + "\n")
    w.commit_base("chore: record a big file")

    result = burndown(w)

    assert result.returncode == 0, out(result)
    files = job_files(api.user())
    assert ".baselines/size.json" in files and "src/big.py" in files
    assert "src/other.py" not in files


def dead_code(w):
    return w.maintain("provide", "dead-code", "--local")


def stop_using_the_helper(w):
    """A first run of dead-code, then a commit whose consumer drops the import of `src/util.ts`."""
    w.write("src/util.ts", "export const used = 1;\nexport const helper = 2;\n")
    w.write("src/app.ts", "import { helper } from './util.js';\nconsole.log(helper);\n")
    w.write("src/other.ts", "export const other = 3;\n")
    w.commit_base("feat: add code")
    first = dead_code(w)
    assert first.returncode == 0, out(first)
    assert "the request takes the changes of 30 days" in first.stdout
    fresh_checkout(w)
    w.write("src/app.ts", "console.log(1);\n")
    w.write("src/other.ts", "export const other = 4;\n")
    w.commit_base("refactor: stop using the helper")


def test_dead_code_takes_the_files_whose_import_was_removed(provided, api):
    w = provided
    stop_using_the_helper(w)

    result = dead_code(w)

    assert result.returncode == 0, out(result)
    text = api.user()
    assert job_files(text) == ["src/util.ts"]
    assert section(text, "Removed imports, read only") == {
        "src/util.ts": ["src/app.ts: import { helper } from './util.js';"]}
    assert ":changes-" in api.requests[-1]["headers"]["idempotency-key"]


def test_dead_code_without_a_removed_import_asks_nothing(provided, api):
    w = provided
    assert dead_code(w).returncode == 0
    fresh_checkout(w)
    w.write("src/other.ts", "export const other = 5;\n")
    w.commit_base("feat: change other")
    asked = len(api.requests)

    result = dead_code(w)

    assert result.returncode == 0, out(result)
    assert "no import removed since" in result.stdout
    assert len(api.requests) == asked


def test_changes_files_take_changed_code_and_removed_import_targets(provided, api):
    w = provided
    jobs = w.root / ".maintain/jobs.yaml"
    jobs.write_text(jobs.read_text().replace("files: imports", "files: changes"))
    w.commit_base("chore: dead-code reads the changes")
    stop_using_the_helper(w)

    result = dead_code(w)

    assert result.returncode == 0, out(result)
    assert set(job_files(api.user())) == {"src/app.ts", "src/other.ts", "src/util.ts"}


def test_dead_code_without_code_changes_asks_nothing(provided, api):
    w = provided
    assert dead_code(w).returncode == 0
    fresh_checkout(w)
    asked = len(api.requests)

    result = dead_code(w)

    assert result.returncode == 0, out(result)
    assert "no import removed since" in result.stdout
    assert len(api.requests) == asked


def test_job_rejects_an_unknown_files_value(provided, api):
    w = provided
    jobs = w.root / ".maintain/jobs.yaml"
    jobs.write_text(jobs.read_text().replace("files: imports", "files: everything"))
    w.commit_base("chore: break the manifest")

    result = dead_code(w)

    assert result.returncode == 1
    assert "`files` of `dead-code` is one of all, baselines, changes, imports" in out(result)
