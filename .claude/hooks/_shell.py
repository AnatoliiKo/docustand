"""Shared helpers for the guard hooks: PreToolUse input and a small shell splitter.

Python 3 standard library only. The splitter is not a full shell parser; it
understands quotes, backslashes, comments, heredocs, redirections and
the separators `&&`, `||`, `;`, `|`, `&`, parentheses, backticks and newlines.
"""

import json
import os
import sys

sys.dont_write_bytecode = True

_SEPARATORS = {"&", "|", ";", "(", ")", "`"}


def read_bash_input():
    """Return (command, cwd) for a Bash PreToolUse call, or None to allow."""
    try:
        data = json.loads(sys.stdin.read())
        if data.get("tool_name") != "Bash":
            return None
        command = data["tool_input"]["command"]
        if not isinstance(command, str):
            return None
        return command, data.get("cwd")
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def block(reason):
    sys.stderr.write(reason.rstrip("\n") + "\n")
    sys.exit(2)


def ask(reason):
    """Ask the user to confirm the tool call (Claude Code PreToolUse decision).

    With `--no-ask` the call is blocked instead: Codex skips an `ask` decision and runs the call.
    """
    if "--no-ask" in sys.argv[1:]:
        block(f"{reason} This agent cannot ask the owner: ask in the chat and let the owner make the change.")
    json.dump({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason,
    }}, sys.stdout)
    sys.exit(0)


class Redirect(str):
    """An unquoted redirection operator: `<`, `>`, `>>`, `>|`, `2>`, `&>`, `>&`, `<>` ..."""


def redirects(words):
    """Return the file targets of the output redirections in `words`."""
    targets = []
    for k, w in enumerate(words):
        if isinstance(w, Redirect) and ">" in w and k + 1 < len(words) and not isinstance(words[k + 1], Redirect):
            target = words[k + 1]
            if not (w.endswith("&") and (target.isdigit() or target == "-")):
                targets.append(target)
    return targets


def drop_redirects(words):
    """Return `words` without redirection operators and their targets."""
    result, skip = [], False
    for w in words:
        if skip:
            skip = False
        elif isinstance(w, Redirect):
            skip = True
        else:
            result.append(w)
    return result


def _is_arith(text, i):
    """True when the `((` at `i` opens arithmetic: its closing `)` is directly followed by `)`."""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 1:
                return text[j + 1:j + 2] == ")"
    return False


def split_commands(text):
    """Split `text` into simple commands (lists of unquoted words).

    Heredoc bodies and comments are dropped. Raises ValueError on an
    unterminated quote.
    """
    commands, words = [], []
    cur, has = [], False
    heredocs = []  # (delimiter, strip_tabs) waiting for the next newline
    arith = 0  # parenthesis depth inside $(( )) / (( ))
    i, n = 0, len(text)

    def flush_word():
        nonlocal cur, has
        if has:
            words.append("".join(cur))
        cur, has = [], False

    def flush_command():
        nonlocal words
        flush_word()
        if words:
            commands.append(words)
        words = []

    while i < n:
        c = text[i]
        if c == "\\":
            if i + 1 < n:
                if text[i + 1] != "\n":
                    cur.append(text[i + 1])
                    has = True
                i += 2
            else:
                i += 1
        elif c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                raise ValueError("unterminated single quote")
            cur.append(text[i + 1:end])
            has = True
            i = end + 1
        elif c == '"':
            i += 1
            while True:
                if i >= n:
                    raise ValueError("unterminated double quote")
                if text[i] == "\\" and i + 1 < n and text[i + 1] in '"\\$`\n':
                    if text[i + 1] != "\n":
                        cur.append(text[i + 1])
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    cur.append(text[i])
                    i += 1
            has = True
        elif c in " \t\r":
            flush_word()
            i += 1
        elif c == "\n":
            flush_command()
            i += 1
            for delim, strip_tabs in heredocs:
                while i < n:
                    end = text.find("\n", i)
                    line = text[i:n if end < 0 else end]
                    i = n if end < 0 else end + 1
                    if (line.lstrip("\t") if strip_tabs else line) == delim:
                        break
            heredocs = []
        elif c == "#" and not has:
            while i < n and text[i] != "\n":
                i += 1
        elif arith and c in "()&|;`":
            arith += 1 if c == "(" else -1 if c == ")" else 0
            cur.append(c)
            has = True
            i += 1
        elif c == "(" and text.startswith("((", i) and _is_arith(text, i):
            arith = 2
            cur.append("((")
            has = True
            i += 2
        elif (c == "<" and text.startswith("<<", i) and not text.startswith("<<<", i)
              and not text[i + 2:i + 3].isdigit() and not arith):
            j = i + 2
            strip_tabs = j < n and text[j] == "-"
            if strip_tabs:
                j += 1
            while j < n and text[j] in " \t":
                j += 1
            delim = []
            while j < n and text[j] not in " \t\r\n;&|()<>":
                if text[j] in "'\"":
                    end = text.find(text[j], j + 1)
                    if end < 0:
                        raise ValueError("unterminated heredoc delimiter")
                    delim.append(text[j + 1:end])
                    j = end + 1
                elif text[j] == "\\":
                    j += 1
                else:
                    delim.append(text[j])
                    j += 1
            heredocs.append(("".join(delim), strip_tabs))
            flush_word()
            i = j
        elif c in "<>" and not arith and text[i:i + 2] not in ("<<", "<("):
            fd = "".join(cur)
            if has and (fd.isdigit() or fd == "&"):
                cur, has = [], False
            else:
                flush_word()
                fd = ""
            op = fd + c
            i += 1
            if i < n and text[i] in (">|&" if c == ">" else ">&"):
                op += text[i]
                i += 1
            words.append(Redirect(op))
        elif c in _SEPARATORS:
            if c == "&" and text[i + 1:i + 2] == ">":
                cur.append(c)  # redirections such as 2>&1 and &>file
                has = True
            else:
                flush_command()
            i += 1
        else:
            cur.append(c)
            has = True
            i += 1
    flush_command()
    return commands


# Commands that run their arguments as a command, with their options that take a value
# (short letters, long names).
_WRAPPERS = {
    "sudo": ("ugCDhprRtTU", {"--user", "--group", "--close-from", "--chdir", "--chroot", "--host",
                             "--prompt", "--role", "--type", "--command-timeout", "--other-user"}),
    "doas": ("uC", set()),
    "command": ("", set()),
    "exec": ("a", set()),
    "nohup": ("", set()),
    "setsid": ("", set()),
    "builtin": ("", set()),
    "time": ("of", {"--output", "--format"}),
    "nice": ("n", {"--adjustment"}),
    "stdbuf": ("ioe", {"--input", "--output", "--error"}),
    "env": ("uCS", {"--unset", "--chdir", "--split-string"}),
    "timeout": ("sk", {"--signal", "--kill-after"}),
    # GNU and BSD (macOS) xargs options.
    "xargs": ("nILPsdEaJRS", {"--arg-file", "--delimiter", "--max-args", "--max-procs", "--max-chars"}),
}
# Shell reserved words that may precede a command: `if`, `then`, `{`, `!` ...
_RESERVED = {"{", "}", "!", "if", "then", "elif", "else", "do", "while", "until"}


def _skip_options(words, i, short_values, long_values):
    """Return the index of the first word after the options that start at `i`."""
    while i < len(words) and words[i].startswith("-"):
        w = words[i]
        i += 1
        if w == "--":
            break
        if w.startswith("--"):
            if w in long_values:
                i += 1
        else:
            for k, ch in enumerate(w[1:], 1):
                if ch in short_values:
                    if k == len(w) - 1:
                        i += 1  # the value is the next word
                    break
    return i


def strip_prefix(words):
    """Drop redirections, leading VAR=value words, reserved words and wrappers.

    Wrappers are listed in `_WRAPPERS`; their options are skipped as well.
    Returns (assignments, remaining_words) where assignments is a list of
    (name, value) pairs seen before the real command.
    """
    words = drop_redirects(words)
    assigns, i = [], 0
    while i < len(words):
        w = words[i]
        name, eq, value = w.partition("=")
        wrapper = _WRAPPERS.get(w.rsplit("/", 1)[-1])
        if eq and name.replace("_", "a").isalnum() and not name[:1].isdigit():
            assigns.append((name, value))
            i += 1
        elif w in _RESERVED:
            i += 1
        elif wrapper:
            i = _skip_options(words, i + 1, *wrapper)
            if w.rsplit("/", 1)[-1] == "timeout":
                i += 1  # the duration
        else:
            break
    return assigns, words[i:]


_MAX_DEPTH = 8
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
_SHELL_VALUE = {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}
_FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}


def shell_script(args):
    """Return the script string of `sh [options] -c [options] [--] script`, or None."""
    i, has_c = 0, False
    while i < len(args):
        a = args[i]
        if a == "--":
            i += 1
            break
        if a in _SHELL_VALUE:
            i += 2
        elif len(a) > 1 and a[0] in "-+":
            has_c = has_c or (a[0] == "-" and not a.startswith("--") and "c" in a)
            i += 1
        else:
            break
    return args[i] if has_c and i < len(args) else None


def _collect(words, depth, result):
    result.append(words)
    rest = strip_prefix(words)[1]
    if not rest or depth >= _MAX_DEPTH:
        return
    head = rest[0].rsplit("/", 1)[-1]
    if head == "eval":
        result.extend(all_commands(" ".join(rest[1:]), depth + 1))
    elif head in _SHELLS:
        script = shell_script(rest[1:])
        if script is not None:
            result.extend(all_commands(script, depth + 1))
    elif head == "find":
        i = 1
        while i < len(rest):
            if rest[i] in _FIND_EXEC:
                j = i + 1
                # `+` ends the command only right after `{}`; elsewhere it is an argument.
                while j < len(rest) and not (rest[j] == ";" or (rest[j] == "+" and rest[j - 1] == "{}")):
                    j += 1
                if j > i + 1:
                    _collect(rest[i + 1:j], depth + 1, result)
                i = j
            i += 1


def all_commands(text, depth=0):
    """Like split_commands, plus the commands inside `eval ...`, `sh -c "..."` and `find -exec`."""
    result = []
    for words in split_commands(text):
        _collect(words, depth, result)
    return result


def _change_dir(current, args):
    """Return the directory after `cd args`, or None when it is unknown."""
    args = [a for a in args if a not in ("-L", "-P", "-e", "-@", "--")]
    target = os.path.expanduser(args[0] if args else "~")
    # `cd -`, variables and substitutions resolve only at run time.
    if target == "-" or "$" in target or "`" in target or (current is None and not os.path.isabs(target)):
        return None
    path = os.path.normpath(os.path.join(current or "/", target))
    return path if os.path.isdir(path) else None


def with_directories(commands, cwd):
    """Yield (assignments, words, directory) for each command; `directory` follows `cd` and `pushd`.

    Subshell scope is not tracked: a `cd` inside `( )` or `sh -c` stays in effect for
    later commands. `directory` is None after a `cd` the hook cannot resolve.
    """
    current = cwd
    for words in commands:
        assigns, rest = strip_prefix(words)
        if rest[:1] in (["cd"], ["pushd"]):
            current = _change_dir(current, rest[1:])
        elif rest[:1] == ["popd"]:
            current = None
        yield assigns, rest, current


def gh_repo(args, assigns, value_flags):
    """Return the repository of a gh subcommand: `-R`/`--repo` in `args`, else `GH_REPO`, else None."""
    i = 0
    while i < len(args):
        w = args[i]
        if w in ("-R", "--repo"):
            return args[i + 1] if i + 1 < len(args) else None
        if w.startswith("--repo="):
            return w.split("=", 1)[1]
        if w.startswith("-R") and not w.startswith("--"):
            return w[2:]
        i += 2 if w in value_flags else 1
    return dict(assigns).get("GH_REPO")
