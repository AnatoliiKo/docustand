"""Tests for the guard hooks, .claude/settings.json and .codex/config.toml of the template."""

import json
import os
import re
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from conftest import REPO_ROOT, init_git_repo

HOOKS = REPO_ROOT / "template" / ".claude" / "hooks"
PR_MSG = 'Run the "Before a PR" steps from AGENTS.md and mise run pr-ready first.'

PROTECTED = [
    ".repo.yaml", ".github/renovate.json", "mise.toml", ".mise/conf.d/**",
    ".github/workflows/**", ".claude/settings.json", ".claude/hooks/**", ".codex/**",
    ".mise/tasks/**", ".mise/data/**", ".mise/lib/**", ".github/repo.schema.json", ".baselines/**", ".config/**",
    ".maintain/**", ".mise/**", "mise*.toml", ".mise*.toml", "hk.*", ".hkrc.pkl",
]
TYPESCRIPT_PROTECTED = [
    "eslint.config.mjs", "steiger.config.*",
    "**/package.json", "**/tsconfig*.json", "**/vitest.config.*", "**/vitest.workspace.*",
]


def run_hook(name, command, cwd=None, env=None, tool="Bash", raw=None, args=()):
    payload = raw if raw is not None else json.dumps(
        {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd or os.getcwd())}
    )
    return subprocess.run(
        [sys.executable, str(HOOKS / f"{name}.py"), *args], input=payload,
        capture_output=True, text=True, env=env,
    )


def bash(command, **kw):
    return run_hook("guard_bash", command, **kw)


# --- guard_bash: blocked forms ------------------------------------------------

def test_blocks_no_verify():
    r = bash("git commit --no-verify -m x")
    assert r.returncode == 2 and "no-verify" in r.stderr


def test_blocks_short_n():
    assert bash("git commit -n -m x").returncode == 2


def test_blocks_combined_nm():
    assert bash('git commit -nm "x"').returncode == 2


def test_blocks_hookspath_c():
    assert bash("git -c core.hooksPath=/dev/null commit -m x").returncode == 2


def test_blocks_git_config_hookspath():
    assert bash("git config core.hooksPath /dev/null").returncode == 2
    assert bash("git config --local core.hooksPath .git/nope").returncode == 2


def test_blocks_hk_skip_env():
    for cmd in (
        "HK_SKIP_STEPS=typos git commit -m x",
        "HK_SKIP_STEP=typos git commit -m x",
        "HK_SKIP_HOOK=pre-commit git commit -m x",
        "HK_SKIP_HOOKS=pre-commit git commit -m x",
    ):
        assert bash(cmd).returncode == 2, cmd


def test_blocks_hk_zero():
    assert bash("HK=0 git commit -m x").returncode == 2


def test_blocks_hook_config_override():
    assert bash("git -c hook.hk.command=true commit -m x").returncode == 2


def test_blocks_git_config_hook_unset():
    assert bash("git config --unset-all hook.hk.command").returncode == 2
    assert bash("git config --unset hook.hk.command").returncode == 2
    assert bash("git config --remove-section hook.hk").returncode == 2
    assert bash("git config --global hook.hk.command true").returncode == 2


def test_blocks_push_no_verify():
    assert bash("git push --no-verify origin main").returncode == 2


@pytest.mark.parametrize("command", [
    "git -C repo commit --no-verify -m x",
    "git -C repo commit -n -m x",
    "env HK_SKIP_STEPS=typos git commit -m x",
    "env -i HK=0 git commit -m x",
    "export HK=0",
    "export FOO=1 HK_SKIP_HOOKS=pre-commit",
    "git add . && git commit -n -m x",
    "git add .; git commit --no-verify",
    "true | git commit -nm x",
    "git commit -m 'ok'\ngit commit --no-verify -m x",
    "git commit -am x -n",
    'bash -c "git commit -n -m x"',
    "git commit --no-ver -m x",
])
def test_blocks_more_forms(command):
    assert bash(command).returncode == 2, command


def test_blocks_unparsable_with_bypass():
    # Unterminated quote: shlex-style parsing fails, the regex fallback still blocks.
    r = bash('git commit --no-verify -m "unterminated')
    assert r.returncode == 2


def test_unparsable_without_bypass_allowed():
    assert bash('git commit -m "unterminated').returncode == 0


# --- guard_bash: allowed forms ------------------------------------------------

def test_allows_flag_words_in_message():
    assert bash('git commit -m "docs: explain -n and --no-verify"').returncode == 0


@pytest.mark.parametrize("command", [
    "git commit -m'fix: HK=0 and core.hooksPath'",
    "git commit -mx",
    "git commit --message 'say --no-verify'",
    "git commit --message='say -n'",
    "git commit -F msg.txt",
    "git commit -a -m 'note: git config hook.x'",
    "git push -n origin main",
    "git push --dry-run",
    "git status",
    "git config user.name me",
    "git config --get hook.hk.command",
    "git -C repo commit -m x",
    "echo HK=0",
    "git log --grep=--no-verify",
    "# git commit -n",
])
def test_allows_message_values_and_safe_forms(command):
    assert bash(command).returncode == 0, command


def test_allows_heredoc_message():
    cmd = (
        "git commit -F - <<'EOF'\n"
        "fix: stop using --no-verify and -n\n\n"
        "HK=0 git commit -n\n"
        "EOF\n"
    )
    assert bash(cmd).returncode == 0


def test_allows_heredoc_dash_and_commit_substitution():
    cmd = 'git commit -m "$(cat <<-EOF\n\t--no-verify\n\tEOF\n)"'
    assert bash(cmd).returncode == 0


def test_blocks_after_heredoc():
    cmd = "cat <<EOF\nhello\nEOF\ngit commit -n -m x\n"
    assert bash(cmd).returncode == 2


def test_allows_chain_without_bypass():
    assert bash("git add . && git commit -m x").returncode == 0


def test_ignores_non_bash_tool_and_bad_json():
    assert bash("git commit -n", tool="Edit").returncode == 0
    assert run_hook("guard_bash", "", raw="not json").returncode == 0


@pytest.mark.parametrize("command", [
    "{ git commit -n -m x; }",
    "if true; then git commit -n -m x; fi",
    "while true; do git commit -n -m x; done",
    "! git commit -n -m x",
    "(git commit -n -m x)",
    "$((1<<2))\ngit commit -n -m x",
    "x=$((a<<b))\ngit commit --no-verify -m x",
    "echo $((1<<2)) && HK=0 git commit -m x",
    "eval 'git commit -n -m x'",
    "eval git commit --no-verify -m x",
    "nice -n 5 git commit -n -m x",
    "timeout 10 git commit -n -m x",
    "timeout -s KILL 10 git commit -n -m x",
    "echo x | xargs git commit -n -m",
    "xargs -n 1 git commit --no-verify -m",
    "GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
    "GIT_CONFIG_KEY_1=HOOK.hk.command git commit -m x",
    "env GIT_CONFIG_KEY_0=core.hookspath git commit -m x",
    "export GIT_CONFIG_KEY_0=hook.hk.command",
    "GIT_CONFIG_PARAMETERS=\"'core.hookspath=/dev/null'\" git commit -m x",
    "env GIT_CONFIG_PARAMETERS=\"'hook.hk.command=true'\" git commit -m x",
])
def test_blocks_compound_and_wrapped_forms(command):
    assert bash(command).returncode == 2, command


@pytest.mark.parametrize("command", [
    "git config get core.hooksPath",
    "git config get --all hook.hk.command",
    "git config list",
    "GIT_CONFIG_KEY_0=user.name git commit -m x",
    "echo $((1<<2))\ngit commit -m x",
    "if true; then git commit -m x; fi",
    "timeout 10 git status",
])
def test_allows_safe_wrapped_and_read_forms(command):
    assert bash(command).returncode == 0, command


def test_blocks_git_config_new_syntax_writes():
    assert bash("git config set core.hooksPath /dev/null").returncode == 2
    assert bash("git config unset hook.hk.command").returncode == 2


@pytest.mark.parametrize("command", [
    "sudo -u bob git commit -n -m x",
    "sudo -E -g staff -- git commit --no-verify -m x",
    "sudo --user=bob git commit -n -m x",
    "sudo -Eu bob HK=0 git commit -m x",
    "/usr/bin/sudo -u bob git commit -n -m x",
    'bash -c "git commit --no-verify -m x"',
    "sh -c 'git commit -n -m x'",
    "bash -lc 'git commit -n -m x'",
    "bash -ec 'true && git commit --no-verify -m x'",
    "sudo -u bob bash -c 'git commit -n -m x'",
    "nohup git commit -n -m x",
    "nice -n 5 git commit --no-verify -m x",
    "nice -5 git commit -n -m x",
    "time -p git commit -n -m x",
    "command git commit -n -m x",
    "command -p git commit --no-verify -m x",
    "exec git commit -n -m x",
    "exec -a name git commit -n -m x",
    ">out.log git commit -n -m x",
    "2>&1 git commit --no-verify -m x",
    'bash -c -- "git commit -n -m x"',
    "sh -c -- 'git commit --no-verify -m x'",
    "bash -o pipefail -c 'git commit -n -m x'",
    "bash -c -e 'git commit -n -m x'",
    "sudo -R / git commit -n -m x",
    "sudo --chroot / git commit -n -m x",
    "sudo -C 3 -D /tmp -p pw -r role -t type -T 5 -U bob -h host git commit -n -m x",
    "doas -u bob git commit -n -m x",
    "setsid git commit --no-verify -m x",
    "stdbuf -o L git commit -n -m x",
    "stdbuf --output=L -e 0 git commit -n -m x",
    "find . -name x -exec git commit -n -m x \\;",
    "find . -execdir git commit --no-verify -m x {} +",
    "find . -exec sudo -u bob git commit -n -m x \\;",
    "find . -exec git commit -m + -n \\;",
    "find . -exec git commit -m x + -n \\;",
    "find . -exec xargs -E + git commit -n \\;",
    "echo x | xargs -J % git commit -n -m %",
    "echo x | xargs -R 2 -I % git commit -n -m %",
    "echo x | xargs -S 512 -I % git commit --no-verify -m %",
    "echo x | xargs -L 1 git commit -n -m",
])
def test_blocks_wrapper_forms(command):
    assert bash(command).returncode == 2, command


@pytest.mark.parametrize("command", [
    "bash -c \"git commit -m 'docs: explain -n and --no-verify'\"",
    "sh -c 'git commit --message \"say --no-verify\"'",
    "sudo -u bob git commit -m x",
    "nohup git push origin main > push.log 2>&1",
    "time -p git status",
    "find . -name '*.py' -exec grep -n x {} \\;",
    "find . -name x -exec cat {} +",
    "find . -exec cat {} + -name x -exec git status \\;",
    "bash script.sh -c 'git commit -n -m x'",
])
def test_allows_safe_wrapper_forms(command):
    assert bash(command).returncode == 0, command


# --- guard_bash: writes to protected files ----------------------------------

ASK_FIXTURE = [".repo.yaml", ".config/hk.pkl", ".baselines/size.json", ".mise/tasks/**"]


@pytest.fixture
def project(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps(
        {"permissions": {"ask": [f"Edit(/{p})" for p in ASK_FIXTURE] + ["Bash(rm:*)"]}}))
    (tmp_path / "sub").mkdir()
    return tmp_path


def bash_in(project, command, cwd=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return bash(command, cwd=cwd or project, env=env)


def decision(result):
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None
    out = json.loads(result.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecisionReason"]
    return out["permissionDecision"]


@pytest.mark.parametrize("command", [
    "sed -i 's/a/b/' .repo.yaml",
    "sed -i '' 's/a/b/' .repo.yaml",
    "sed -Ei.bak -e 's/a/b/' .repo.yaml",
    "sed --in-place 's/a/b/' .config/hk.pkl",
    "perl -pi -e 's/a/b/' .repo.yaml",
    "echo x >> .baselines/size.json",
    "echo x > .repo.yaml",
    "echo x>.repo.yaml",
    "cat a 2> .config/hk.pkl",
    "cat a &> .config/hk.pkl",
    "echo x >| .repo.yaml",
    "exec 3<> .repo.yaml",
    "cat > .repo.yaml <<EOF\nlevel: base\nEOF\n",
    "tee .repo.yaml",
    "echo x | tee -a .repo.yaml",
    "echo x | sudo tee .repo.yaml > /dev/null",
    "cp x .repo.yaml",
    "cp -f x .mise/tasks/check",
    "cp x .mise/tasks",
    "cp a b -t .mise/tasks",
    "cp --target-directory=.mise/tasks a",
    "cp sub/.repo.yaml .",
    "mv x .config/hk.pkl",
    "mv .config/hk.pkl .config/hk.pkl.old",
    "bash -c 'echo x > .repo.yaml'",
    "git status && echo x >> .baselines/size.json",
])
def test_asks_on_protected_write(project, command):
    assert decision(bash_in(project, command)) == "ask", command


def test_nesting_depth_eight():
    command = "git commit -n -m x"
    for _ in range(8):
        command = "eval " + command
    assert bash(command).returncode == 2


@pytest.mark.parametrize("command", [
    "mv .mise/tasks /tmp/x",
    "mv .mise /tmp/x",
    "cp -r tasks .mise/",
    "echo x > .REPO.yaml",
    "cp x .Mise/Tasks/check",
    "sed -i 's/a/b/' ./sub/../.CONFIG/HK.pkl",
])
def test_asks_on_protected_directory_and_case(project, command):
    assert decision(bash_in(project, command)) == "ask", command


@pytest.mark.parametrize("command", [
    "echo x > .repo.yaml; echo $'it\\'s'",
    "cp x .mise/tasks/check; echo \"unterminated",
    "sed -i s/a/b/ .config/hk.pkl 'unterminated",
])
def test_asks_on_unparsable_protected_write(project, command):
    assert decision(bash_in(project, command)) == "ask", command


@pytest.mark.parametrize("command", [
    "cat .repo.yaml; echo \"unterminated",
    "echo x > notes.txt; echo \"unterminated",
    "mv a b; echo 'unterminated",
])
def test_allows_unparsable_without_protected_write(project, command):
    assert decision(bash_in(project, command)) is None, command


def test_asks_on_absolute_and_relative_paths(project):
    assert decision(bash_in(project, f"echo x > {project}/.repo.yaml")) == "ask"
    assert decision(bash_in(project, "echo x > ../.repo.yaml", cwd=project / "sub")) == "ask"
    assert decision(bash_in(project, "echo x > .repo.yaml", cwd=project / "sub")) is None


@pytest.mark.parametrize("command", [
    "cat .repo.yaml",
    "grep level .repo.yaml > out.txt",
    "cp .repo.yaml backup.yaml",
    "sed 's/a/b/' .repo.yaml",
    "sed -n 1p .repo.yaml",
    "perl -ne 'print' .repo.yaml",
    "echo x > /dev/null 2>&1",
    "echo '> .repo.yaml'",
    "echo x > notes.txt",
    "tee out.log < .repo.yaml",
    "wc -l <.repo.yaml >count.txt",
    "cat <<< .repo.yaml > out.txt",
    "cp .mise/tasks/check /tmp/check",
    "echo $((1>2)) > out.txt",
])
def test_allows_reading_protected_files(project, command):
    assert decision(bash_in(project, command)) is None, command


def test_block_wins_over_ask(project):
    r = bash_in(project, "sed -i 's/a/b/' .repo.yaml && git commit -n -m x")
    assert r.returncode == 2 and not r.stdout.strip()


def test_no_ask_without_settings(tmp_path):
    assert decision(bash_in(tmp_path, "echo x > .repo.yaml")) is None


def test_no_ask_flag_blocks_protected_write(project):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    r = run_hook("guard_bash", "echo x > .repo.yaml", cwd=project, env=env, args=["--no-ask"])

    assert r.returncode == 2 and not r.stdout.strip()
    assert ".repo.yaml" in r.stderr and "cannot ask the owner" in r.stderr


def test_no_ask_flag_allows_other_writes(project):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    assert run_hook("guard_bash", "echo x > notes.txt", cwd=project, env=env, args=["--no-ask"]).returncode == 0


# --- guard_patch (Codex apply_patch) ------------------------------------------

def patch_in(project, patch, cwd=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return run_hook("guard_patch", patch, cwd=cwd or project, env=env, tool="apply_patch")


def _patch(*headers):
    return "*** Begin Patch\n" + "".join(f"*** {h}\n+x\n" for h in headers) + "*** End Patch"


@pytest.mark.parametrize("header", [
    "Update File: .repo.yaml",
    "Add File: .mise/tasks/check-new",
    "Delete File: .config/hk.pkl",
    "Add File: .MISE/tasks/x",
])
def test_patch_blocks_protected_edit(project, header):
    r = patch_in(project, _patch("Add File: notes.txt", header))

    assert r.returncode == 2, header
    assert header.split(": ", 1)[1] in r.stderr


def test_patch_blocks_move_to_protected_path(project):
    r = patch_in(project, "*** Begin Patch\n*** Update File: x.txt\n*** Move to: .repo.yaml\n*** End Patch")
    assert r.returncode == 2 and ".repo.yaml" in r.stderr


def test_patch_resolves_paths_from_cwd(project):
    assert patch_in(project, _patch("Update File: ../.repo.yaml"), cwd=project / "sub").returncode == 2
    assert patch_in(project, _patch(f"Update File: {project}/.repo.yaml")).returncode == 2
    assert patch_in(project, _patch("Update File: .repo.yaml"), cwd=project / "sub").returncode == 0


@pytest.mark.parametrize("header", ["Add File: notes.txt", "Update File: src/.repo.yaml.md", "Update File: ../outside"])
def test_patch_allows_other_edits(project, header):
    assert patch_in(project, _patch(header)).returncode == 0, header


def test_patch_ignores_other_tools(project):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    r = run_hook("guard_patch", _patch("Update File: .repo.yaml"), cwd=project, env=env, tool="Bash")
    assert r.returncode == 0
    assert run_hook("guard_patch", "", raw="not json").returncode == 0


# --- guard_pr_create ----------------------------------------------------------

def _standard(path: Path) -> Path:
    """A checkout under the standard: `.repo.yaml` in its root."""
    repo = init_git_repo(path)
    (repo / ".repo.yaml").write_text("project_name: demo\n")
    subprocess.run(["git", "-C", str(repo), "add", ".repo.yaml"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "standard"], check=True, capture_output=True)
    return repo

def _mark(repo: Path, content=None):
    path = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-path", "pr-ready"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    path = Path(path) if os.path.isabs(path) else repo / path
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True,
    ).stdout.strip()
    path.write_text((content if content is not None else head) + "\n")


def test_pr_create_blocked_without_mark(tmp_path):
    repo = _standard(tmp_path / "r")
    r = run_hook("guard_pr_create", "gh pr create --fill", cwd=repo)
    assert r.returncode == 2
    assert PR_MSG in r.stderr
    assert "docustand" not in r.stderr


def test_pr_create_blocked_with_stale_mark(tmp_path):
    repo = _standard(tmp_path / "r")
    _mark(repo, "0" * 40)
    assert run_hook("guard_pr_create", "gh pr create", cwd=repo).returncode == 2


def test_pr_create_allowed_with_mark(tmp_path):
    repo = _standard(tmp_path / "r")
    _mark(repo)
    assert run_hook("guard_pr_create", "git push && gh pr create --fill", cwd=repo).returncode == 0


def test_pr_create_blocked_after_new_commit(tmp_path):
    repo = _standard(tmp_path / "r")
    _mark(repo)
    subprocess.run(["git", "-C", str(repo), "commit", "--allow-empty", "-m", "more"], check=True,
                   capture_output=True)
    assert run_hook("guard_pr_create", "gh pr create", cwd=repo).returncode == 2


def test_pr_create_in_worktree(tmp_path):
    repo = _standard(tmp_path / "r")
    wt = tmp_path / "wt"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "feat", str(wt)],
                   check=True, capture_output=True)
    assert run_hook("guard_pr_create", "gh pr create", cwd=wt).returncode == 2
    _mark(wt)
    assert run_hook("guard_pr_create", "gh pr create", cwd=wt).returncode == 0


@pytest.mark.parametrize("command", [
    "gh pr new -t x",
    "{ gh pr create --fill; }",
    "if true; then gh pr create; fi",
    "timeout 30 gh pr create",
    "eval 'gh pr create --fill'",
])
def test_pr_create_alias_and_wrapped_forms_blocked(tmp_path, command):
    repo = _standard(tmp_path / "r")
    assert run_hook("guard_pr_create", command, cwd=repo).returncode == 2


def _remote(repo: Path, slug):
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", f"git@github.com:{slug}.git"],
                   check=True, capture_output=True)
    return repo


def test_pr_create_follows_cd(tmp_path):
    session = _standard(tmp_path / "session")
    other = _standard(tmp_path / "other")
    _mark(other)
    assert run_hook("guard_pr_create", f"cd {other} && gh pr create", cwd=session).returncode == 0
    assert run_hook("guard_pr_create", "cd ../other && gh pr create", cwd=session).returncode == 0
    _mark(session)
    assert run_hook("guard_pr_create", "pushd ../session; cd ../other && gh pr create",
                    cwd=session).returncode == 0
    fresh = _standard(tmp_path / "fresh")
    assert run_hook("guard_pr_create", f"cd {fresh} && gh pr create", cwd=session).returncode == 2


@pytest.mark.parametrize("command", [
    "gh pr create --repo o/other --fill",
    "gh pr create -R o/other",
    "gh pr create --repo=o/other",
    "gh pr create -Ro/other",
    "GH_REPO=o/other gh pr create",
    'cd "$OTHER" && gh pr create',
    "cd - && gh pr create",
    "cd /no/such/dir; gh pr create",
])
def test_pr_create_passes_unknown_checkout(tmp_path, command):
    session = _remote(_standard(tmp_path / "session"), "o/session")
    assert run_hook("guard_pr_create", command, cwd=session).returncode == 0


@pytest.mark.parametrize("command", [
    "gh pr create --repo o/session",
    "gh pr create -R github.com/O/Session --fill",
    "gh pr create --repo https://github.com/o/session.git",
    "gh pr create -t -R --repo o/session",
])
def test_pr_create_repo_of_session_blocked(tmp_path, command):
    session = _remote(_standard(tmp_path / "session"), "o/session")
    assert run_hook("guard_pr_create", command, cwd=session).returncode == 2
    _mark(session)
    assert run_hook("guard_pr_create", command, cwd=session).returncode == 0


def test_pr_create_repo_found_by_git_c(tmp_path):
    session = _remote(_standard(tmp_path / "session"), "o/session")
    _mark(session)
    other = _remote(_standard(tmp_path / "other"), "o/other")
    command = f"git -C {other} push -u origin feat && gh pr create --repo o/other --fill"
    assert run_hook("guard_pr_create", command, cwd=session).returncode == 2
    _mark(other)
    assert run_hook("guard_pr_create", command, cwd=session).returncode == 0


def test_pr_create_ignores_other_commands(tmp_path):
    repo = _standard(tmp_path / "r")
    assert run_hook("guard_pr_create", "gh pr view 3", cwd=repo).returncode == 0
    assert run_hook("guard_pr_create", 'git commit -m "gh pr create"', cwd=repo).returncode == 0
    assert run_hook("guard_pr_create", "gh pr create", cwd=repo, tool="Edit").returncode == 0


@pytest.mark.parametrize("command", ["gh pr create --fill", "gh pr create --repo o/other --fill"])
def test_pr_create_passes_a_checkout_outside_the_standard(tmp_path, command):
    session = _standard(tmp_path / "session")
    other = _remote(init_git_repo(tmp_path / "other"), "o/other")
    (other / "sub").mkdir()
    assert run_hook("guard_pr_create", f"cd {other} && {command}", cwd=session).returncode == 0
    assert run_hook("guard_pr_create", "gh pr create", cwd=other / "sub").returncode == 0
    (other / ".repo.yaml").write_text("project_name: other\n")
    assert run_hook("guard_pr_create", f"cd {other} && {command}", cwd=session).returncode == 2


# --- guard_pr_merge -----------------------------------------------------------

def fake_gh(tmp_path, stdout, code=0):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    script = bindir / "gh"
    script.write_text(
        "#!/bin/sh\n"
        f'echo "$@" > "{tmp_path}/gh-args"\n'
        f'pwd > "{tmp_path}/gh-cwd"\n'
        f"cat <<'JSON'\n{stdout}\nJSON\n"
        f"exit {code}\n"
    )
    script.chmod(0o755)
    return {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}


def test_pr_merge_blocked_on_failure(tmp_path):
    env = fake_gh(tmp_path, '[{"name":"ci","state":"FAILURE"},{"name":"lint","state":"SUCCESS"}]')
    r = run_hook("guard_pr_merge", "gh pr merge 5 --squash", cwd=tmp_path, env=env)
    assert r.returncode == 2
    assert "ci" in r.stderr
    assert "lint" not in r.stderr
    assert (tmp_path / "gh-args").read_text().split() == ["pr", "checks", "5", "--json", "state,name"]


def test_pr_merge_allowed_on_success(tmp_path):
    env = fake_gh(tmp_path, '[{"name":"ci","state":"SUCCESS"},{"name":"opt","state":"SKIPPED"}]')
    assert run_hook("guard_pr_merge", "gh pr merge --squash", cwd=tmp_path, env=env).returncode == 0
    assert (tmp_path / "gh-args").read_text().split() == ["pr", "checks", "--json", "state,name"]


def test_pr_merge_blocked_on_pending(tmp_path):
    env = fake_gh(tmp_path, '[{"name":"ci","state":"PENDING"}]')
    r = run_hook("guard_pr_merge", "gh pr merge 5", cwd=tmp_path, env=env)
    assert r.returncode == 2 and "ci" in r.stderr


def test_pr_merge_blocked_without_checks(tmp_path):
    env = fake_gh(tmp_path, "[]")
    r = run_hook("guard_pr_merge", "gh pr merge 5", cwd=tmp_path, env=env)
    assert r.returncode == 2 and "no checks reported" in r.stderr

    env = fake_gh(tmp_path, "", code=1)
    r = run_hook("guard_pr_merge", "gh pr merge 5", cwd=tmp_path, env=env)
    assert r.returncode == 2 and "no checks reported" in r.stderr

    env = fake_gh(tmp_path, "not json")
    assert run_hook("guard_pr_merge", "gh pr merge 5", cwd=tmp_path, env=env).returncode == 2


def test_pr_merge_blocked_when_gh_missing(tmp_path):
    env = {**os.environ, "PATH": str(tmp_path / "empty")}
    r = run_hook("guard_pr_merge", "gh pr merge 5", cwd=tmp_path, env=env)
    assert r.returncode == 2 and "no checks reported" in r.stderr


def test_pr_merge_blocked_on_timeout(tmp_path, monkeypatch):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text("#!/bin/sh\nsleep 5\n")
    gh.chmod(0o755)
    src = (HOOKS / "guard_pr_merge.py").read_text().replace("timeout=30", "timeout=0.5")
    patched = tmp_path / "guard_pr_merge.py"
    patched.write_text(src)
    (tmp_path / "_shell.py").write_text((HOOKS / "_shell.py").read_text())
    env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    r = subprocess.run(
        [sys.executable, str(patched)], capture_output=True, text=True, env=env,
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "gh pr merge 5"}, "cwd": str(tmp_path)}),
    )
    assert r.returncode == 2 and "no checks reported" in r.stderr


def test_pr_merge_wrapped_form_blocked(tmp_path):
    env = fake_gh(tmp_path, "[]")
    assert run_hook("guard_pr_merge", "{ gh pr merge 5; }", cwd=tmp_path, env=env).returncode == 2


def test_pr_merge_follows_cd(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    env = fake_gh(tmp_path, '[{"name":"ci","state":"SUCCESS"}]')
    assert run_hook("guard_pr_merge", "cd other && gh pr merge 5", cwd=tmp_path, env=env).returncode == 0
    assert Path((tmp_path / "gh-cwd").read_text().strip()).resolve() == other.resolve()


def test_pr_merge_unknown_directory_blocked(tmp_path):
    env = fake_gh(tmp_path, '[{"name":"ci","state":"SUCCESS"}]')
    r = run_hook("guard_pr_merge", 'cd "$REPO" && gh pr merge 5', cwd=tmp_path, env=env)
    assert r.returncode == 2 and "-R OWNER/REPO" in r.stderr
    assert not (tmp_path / "gh-args").exists()


@pytest.mark.parametrize("command, args", [
    ('cd "$REPO" && gh pr merge 5 -R o/r', ["pr", "checks", "5", "-R", "o/r", "--json", "state,name"]),
    ("GH_REPO=o/r gh pr merge 5", ["pr", "checks", "5", "-R", "o/r", "--json", "state,name"]),
    ("cd - && gh pr merge https://github.com/o/r/pull/5",
     ["pr", "checks", "https://github.com/o/r/pull/5", "--json", "state,name"]),
])
def test_pr_merge_repo_without_directory(tmp_path, command, args):
    env = fake_gh(tmp_path, '[{"name":"ci","state":"SUCCESS"}]')
    assert run_hook("guard_pr_merge", command, cwd=tmp_path, env=env).returncode == 0
    assert (tmp_path / "gh-args").read_text().split() == args


def test_pr_merge_ignores_other_commands(tmp_path):
    env = fake_gh(tmp_path, "[]")
    assert run_hook("guard_pr_merge", "gh pr view 5", cwd=tmp_path, env=env).returncode == 0
    assert run_hook("guard_pr_merge", "echo gh pr merge", cwd=tmp_path, env=env).returncode == 0


# --- settings.json ------------------------------------------------------------

def _settings(project):
    return json.loads((project / ".claude" / "settings.json").read_text())


def test_settings_json_valid(render, tmp_path):
    settings = _settings(render(tmp_path, project_name="demo"))

    assert settings["attribution"]["sessionUrl"] is False
    assert settings["attribution"]["commit"] == "" and settings["attribution"]["pr"] == ""
    assert settings["autoMemoryEnabled"] is False
    assert settings["includeGitInstructions"] is False
    ask = settings["permissions"]["ask"]
    for path in PROTECTED:
        assert f"Edit(/{path})" in ask, path
    assert "Edit(/.mise/tasks/**)" in ask and "Edit(/.github/repo.schema.json)" in ask
    assert "Edit(/.tflint.hcl)" not in ask
    assert sorted(ask) == sorted(f"Edit(/{p})" for p in PROTECTED)


@pytest.mark.parametrize("path", [".mise/config.toml", "mise.local.toml", ".mise.toml", "hk.local.pkl",
                                  ".maintain/jobs.yaml"])
def test_guard_asks_before_write_to_tool_override(render, tmp_path, path):
    dest = render(tmp_path, project_name="demo")

    assert decision(bash_in(dest, f"cp x {path}")) == "ask"


def test_settings_typescript_protects_profile_files(render, tmp_path):
    ask = _settings(render(tmp_path, project_name="demo", stack=["typescript"]))["permissions"]["ask"]

    assert sorted(ask) == sorted(f"Edit(/{p})" for p in PROTECTED + TYPESCRIPT_PROTECTED)


def test_settings_terraform_protects_tflint(render, tmp_path):
    settings = _settings(render(tmp_path, project_name="demo", stack=["terraform"]))
    assert "Edit(/.tflint.hcl)" in settings["permissions"]["ask"]


def test_settings_deny_github_mcp(render, tmp_path):
    deny = _settings(render(tmp_path, project_name="demo"))["permissions"]["deny"]
    for prefix in ("mcp__github__", "mcp__plugin_github_github__"):
        for tool in ("merge_pull_request", "push_files", "create_or_update_file"):
            assert prefix + tool in deny


def test_settings_hooks_and_plugins(render, tmp_path):
    settings = _settings(render(tmp_path, project_name="demo"))

    pre = settings["hooks"]["PreToolUse"]
    assert len(pre) == 1 and pre[0]["matcher"] == "Bash"
    commands = [h["command"] for h in pre[0]["hooks"]]
    assert commands == [
        f'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{n}.py"'
        for n in ("guard_bash", "guard_pr_create", "guard_pr_merge")
    ]
    assert all(h["type"] == "command" for h in pre[0]["hooks"])
    assert settings["enabledPlugins"] == {
        "docustand@docustand": True,
        "superpowers@superpowers-marketplace": True,
    }
    assert settings["extraKnownMarketplaces"] == {
        "docustand": {"source": {"source": "github", "repo": "AnatoliiKo/docustand"}},
        "superpowers-marketplace": {"source": {"source": "github", "repo": "obra/superpowers-marketplace"}},
    }


def test_hooks_rendered_executable_and_clean(render, tmp_path):
    dest = render(tmp_path, project_name="demo")
    for name in ("guard_bash", "guard_patch", "guard_pr_create", "guard_pr_merge"):
        path = dest / ".claude" / "hooks" / f"{name}.py"
        assert path.stat().st_mode & stat.S_IXUSR, name
        assert "docustand" not in path.read_text()


# --- .codex/config.toml -------------------------------------------------------

def _codex_hooks(project):
    return tomllib.loads((project / ".codex" / "config.toml").read_text())["hooks"]["PreToolUse"]


def test_codex_config_runs_the_guard_hooks(render, tmp_path):
    groups = {g["matcher"]: [h["command"] for h in g["hooks"]] for g in _codex_hooks(render(tmp_path, project_name="demo"))}
    root = 'python3 "$(git rev-parse --show-toplevel)/.claude/hooks/'

    assert groups["Bash"] == [f"{root}guard_bash.py\" --no-ask", f'{root}guard_pr_create.py"', f'{root}guard_pr_merge.py"']
    assert groups["apply_patch"] == [f'{root}guard_patch.py"']


def test_codex_config_denies_github_mcp_writes(render, tmp_path):
    group = next(g for g in _codex_hooks(render(tmp_path, project_name="demo")) if g["matcher"].startswith("^mcp__"))
    matcher = re.compile(group["matcher"])
    for prefix in ("mcp__github__", "mcp__plugin_github_github__"):
        for tool in ("merge_pull_request", "push_files", "create_or_update_file"):
            assert matcher.search(prefix + tool)
    assert not matcher.search("mcp__github__get_pull_request")
    result = subprocess.run(["sh", "-c", group["hooks"][0]["command"]], capture_output=True, text=True)
    assert result.returncode == 2 and result.stderr.strip()


def test_codex_hooks_run_from_a_subdirectory(render, tmp_path):
    dest = render(tmp_path, project_name="demo")
    init_git_repo(dest)
    (dest / "sub").mkdir()
    command = _codex_hooks(dest)[0]["hooks"][0]["command"]
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo x > ../.repo.yaml"},
                          "cwd": str(dest / "sub"), "turn_id": "t"})
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}

    result = subprocess.run(["sh", "-c", command], cwd=dest / "sub", input=payload, capture_output=True, text=True, env=env)

    assert result.returncode == 2 and ".repo.yaml" in result.stderr
