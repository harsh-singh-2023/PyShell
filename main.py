#!/usr/bin/env python3
import os
import sys
import shlex
import subprocess
try:
    import readline
except ImportError:
    readline = None

BUILTINS = ["echo", "exit", "type", "pwd", "cd", "history"]
HISTFILE_ENV = "HISTFILE"
history_list = []
last_appended_index = 0  # tracks how much of history_list has been written to file


# ---------------------------------------------------------------------------
# Tokenizer: handles single quotes, double quotes, backslash escaping,
# and redirection operators (>, >>, 2>, 2>>, 1>, 1>>)
# ---------------------------------------------------------------------------
def tokenize(line):
    tokens = []
    current = []
    i = 0
    n = len(line)
    in_single = False
    in_double = False
    has_content = False

    while i < n:
        ch = line[i]

        if in_single:
            if ch == "'":
                in_single = False
            else:
                current.append(ch)
            i += 1
            continue

        if in_double:
            if ch == '"':
                in_double = False
            elif ch == "\\" and i + 1 < n and line[i + 1] in ('\\', '$', '"', '\n', '`'):
                current.append(line[i + 1])
                i += 1
            else:
                current.append(ch)
            i += 1
            continue

        if ch == "'":
            in_single = True
            has_content = True
            i += 1
            continue

        if ch == '"':
            in_double = True
            has_content = True
            i += 1
            continue

        if ch == "\\":
            if i + 1 < n:
                current.append(line[i + 1])
                i += 2
                has_content = True
                continue
            else:
                i += 1
                continue

        if ch.isspace():
            if has_content or current:
                tokens.append("".join(current))
                current = []
                has_content = False
            i += 1
            continue

        # Redirection operators: >>, >, 2>>, 2>, 1>>, 1>
        if ch in (">",) or (ch.isdigit() and i + 1 < n and line[i + 1] == ">"):
            # flush current word first
            if has_content or current:
                tokens.append("".join(current))
                current = []
                has_content = False

            fd = ""
            if ch.isdigit():
                fd = ch
                i += 1
                ch = line[i]

            if ch == ">":
                if i + 1 < n and line[i + 1] == ">":
                    tokens.append((fd or "1") + ">>")
                    i += 2
                else:
                    tokens.append((fd or "1") + ">")
                    i += 1
                continue

        current.append(ch)
        has_content = True
        i += 1

    if has_content or current:
        tokens.append("".join(current))

    return tokens


REDIR_OPS = {"1>", ">", "1>>", ">>", "2>", "2>>"}


def parse_redirections(tokens):
    """Extract redirection targets from a token list; return (clean_args, redirs)."""
    clean = []
    redirs = {}  # e.g. {'stdout': (path, mode), 'stderr': (path, mode)}
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in REDIR_OPS and i + 1 < len(tokens):
            target = tokens[i + 1]
            if tok in ("1>", ">"):
                redirs["stdout"] = (target, "w")
            elif tok == "1>>" or tok == ">>":
                redirs["stdout"] = (target, "a")
            elif tok == "2>":
                redirs["stderr"] = (target, "w")
            elif tok == "2>>":
                redirs["stderr"] = (target, "a")
            i += 2
            continue
        clean.append(tok)
        i += 1
    return clean, redirs


def split_pipeline(tokens):
    """Split tokens on bare '|' into a list of token lists (one per pipeline stage)."""
    stages = [[]]
    for tok in tokens:
        if tok == "|":
            stages.append([])
        else:
            stages[-1].append(tok)
    return stages


# ---------------------------------------------------------------------------
# PATH lookup
# ---------------------------------------------------------------------------
def find_executable(command):
    if os.path.isabs(command) or command.startswith("./") or command.startswith("../"):
        if os.path.isfile(command) and os.access(command, os.X_OK):
            return command
        return None
    path_env = os.environ.get("PATH", "")
    for directory in path_env.split(os.pathsep):
        full_path = os.path.join(directory, command)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return None


def find_all_executables_with_prefix(prefix):
    """Used by tab completion: search PATH for all executables starting with prefix."""
    results = set()
    path_env = os.environ.get("PATH", "")
    for directory in path_env.split(os.pathsep):
        if not os.path.isdir(directory):
            continue
        try:
            for name in os.listdir(directory):
                full_path = os.path.join(directory, name)
                if name.startswith(prefix) and os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                    results.add(name)
        except OSError:
            continue
    return results


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
def load_history_file(path):
    global history_list, last_appended_index
    if path and os.path.isfile(path):
        with open(path, "r") as f:
            for line in f:
                line = line.rstrip("\n")
                if line:
                    history_list.append(line)
                    if readline is not None:
                        readline.add_history(line)
    last_appended_index = len(history_list)


def write_history_file(path, append=False):
    global last_appended_index
    if not path:
        return
    mode = "a" if append else "w"
    lines = history_list[last_appended_index:] if append else history_list
    with open(path, mode) as f:
        for line in lines:
            f.write(line + "\n")
    last_appended_index = len(history_list)


def cmd_history(args):
    if args and args[0] == "-r" and len(args) > 1:
        load_history_file(args[1])
        return
    if args and args[0] == "-w" and len(args) > 1:
        write_history_file(args[1], append=False)
        return
    if args and args[0] == "-a" and len(args) > 1:
        write_history_file(args[1], append=True)
        return

    start = 0
    if args:
        try:
            n = int(args[0])
            start = max(0, len(history_list) - n)
        except ValueError:
            pass
    for idx in range(start, len(history_list)):
        print(f"{idx + 1}  {history_list[idx]}")


# ---------------------------------------------------------------------------
# Tab completion
# ---------------------------------------------------------------------------
def completer(text, state):
    candidates = sorted(set([b for b in BUILTINS if b.startswith(text)]) |
                         find_all_executables_with_prefix(text))
    if state < len(candidates):
        return candidates[state] + " "
    return None


def setup_readline():
    if readline is None:
        return
    readline.set_completer(completer)
    readline.parse_and_bind("tab: complete")
    readline.set_completer_delims(" \t\n")


# ---------------------------------------------------------------------------
# Builtin execution (with redirection support applied by caller)
# ---------------------------------------------------------------------------
def run_builtin(cmd, args, stdout_stream, stderr_stream):
    if cmd == "echo":
        print(" ".join(args), file=stdout_stream)
    elif cmd == "pwd":
        print(os.getcwd(), file=stdout_stream)
    elif cmd == "type":
        if not args:
            return
        arg = args[0]
        if arg in BUILTINS:
            print(f"{arg} is a shell builtin", file=stdout_stream)
        else:
            path = find_executable(arg)
            if path:
                print(f"{arg} is {path}", file=stdout_stream)
            else:
                print(f"{arg}: not found", file=stderr_stream)
    elif cmd == "cd":
        if not args:
            target = os.environ.get("HOME", "")
        else:
            target = args[0]
            if target == "~":
                target = os.environ.get("HOME", "")
            elif target.startswith("~/"):
                target = os.path.join(os.environ.get("HOME", ""), target[2:])
        if os.path.isdir(target):
            os.chdir(target)
        else:
            print(f"cd: {target}: No such file or directory", file=stderr_stream)
    elif cmd == "history":
        cmd_history(args)


def open_redirs(redirs):
    """Open file handles for redirection; return dict of stream overrides."""
    streams = {}
    files_to_close = []
    if "stdout" in redirs:
        path, mode = redirs["stdout"]
        f = open(path, mode)
        streams["stdout"] = f
        files_to_close.append(f)
    if "stderr" in redirs:
        path, mode = redirs["stderr"]
        f = open(path, mode)
        streams["stderr"] = f
        files_to_close.append(f)
    return streams, files_to_close


# ---------------------------------------------------------------------------
# Execute a single pipeline (list of stages, each stage = list of tokens)
# ---------------------------------------------------------------------------
def execute_pipeline(stages):
    n = len(stages)

    if n == 1:
        tokens = stages[0]
        args, redirs = parse_redirections(tokens)
        if not args:
            return
        cmd, cmd_args = args[0], args[1:]

        streams, files_to_close = open_redirs(redirs)
        stdout_stream = streams.get("stdout", sys.stdout)
        stderr_stream = streams.get("stderr", sys.stderr)

        try:
            if cmd == "exit":
                for f in files_to_close:
                    f.close()
                raise SystemExit(0)
            elif cmd in BUILTINS:
                run_builtin(cmd, cmd_args, stdout_stream, stderr_stream)
            else:
                path = find_executable(cmd)
                if path:
                    subprocess.run(
                        [cmd] + cmd_args,
                        stdout=streams.get("stdout", None),
                        stderr=streams.get("stderr", None),
                    )
                else:
                    print(f"{cmd}: not found", file=stderr_stream)
        finally:
            for f in files_to_close:
                f.close()
        return

    # Multi-stage pipeline: connect stdout of stage i to stdin of stage i+1
    processes = []
    prev_stdout = None
    for idx, tokens in enumerate(stages):
        args, redirs = parse_redirections(tokens)
        if not args:
            continue
        cmd, cmd_args = args[0], args[1:]
        is_last = idx == n - 1

        streams, files_to_close = open_redirs(redirs)
        stdout_target = streams.get("stdout") if is_last else subprocess.PIPE
        stderr_target = streams.get("stderr", None)

        if cmd in BUILTINS:
            # Run builtin in a subprocess-like manner via a small wrapper so
            # it can participate in the pipe. We fork using subprocess with
            # python -c is overkill; instead run inline for simplicity when
            # it's the only/last stage, otherwise use os.pipe manually.
            r, w = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(r)
                if prev_stdout is not None:
                    os.dup2(prev_stdout, 0)
                os.dup2(w, 1)
                os.close(w)
                out_f = os.fdopen(1, "w")
                err_f = sys.stderr
                run_builtin(cmd, cmd_args, out_f, err_f)
                out_f.flush()
                os._exit(0)
            else:
                os.close(w)
                if prev_stdout is not None:
                    os.close(prev_stdout)
                prev_stdout = r
                processes.append(pid)
        else:
            path = find_executable(cmd)
            if not path:
                print(f"{cmd}: not found", file=sys.stderr)
                if prev_stdout is not None:
                    os.close(prev_stdout)
                prev_stdout = None
                continue
            proc = subprocess.Popen(
                [cmd] + cmd_args,
                stdin=prev_stdout if prev_stdout is not None else None,
                stdout=stdout_target,
                stderr=stderr_target,
            )
            if prev_stdout is not None:
                os.close(prev_stdout)
            prev_stdout = proc.stdout.fileno() if proc.stdout else None
            processes.append(proc)

        for f in files_to_close:
            f.close()

    # Wait for all
    for p in processes:
        if isinstance(p, int):
            os.waitpid(p, 0)
        else:
            p.wait()


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    setup_readline()
    histfile = os.environ.get(HISTFILE_ENV)
    if histfile:
        load_history_file(histfile)

    try:
        while True:
            try:
                line = input("$ ")
            except EOFError:
                break

            if not line.strip():
                continue

            history_list.append(line)

            tokens = tokenize(line)
            if not tokens:
                continue

            stages = split_pipeline(tokens)
            try:
                execute_pipeline(stages)
            except SystemExit:
                if histfile:
                    write_history_file(histfile, append=False)
                sys.exit(0)
    finally:
        if histfile:
            write_history_file(histfile, append=False)


if __name__ == "__main__":
    main()