"""Repo hygiene checks run by CI and by the git hooks in .githooks/.

Standard library only, so the hooks run without the project environment.

    python3 scripts/check_repo.py files            tracked files
    python3 scripts/check_repo.py commits [RANGE]  commit messages (default HEAD)
    python3 scripts/check_repo.py message FILE     one message; FILE may be -

`files` fails on
  - a tracked file that .gitignore ignores: data, extracts, adjudication
    pages, notebook output (CLAUDE.md, repo hygiene; Part 2.4). .gitignore is
    the one list of what is data; this only enforces it against `git add -f`.
  - a notebook with cell outputs, which can carry row-level values.
  - an attribution line in any tracked text file.

`commits` and `message` fail on an attribution line (CLAUDE.md, "remain
anonymous"). A Co-Authored-By naming a person passes.
"""

import json
import re
import subprocess
import sys

VENDORS = r"(claude|anthropic|openai|chatgpt|gpt-\d|copilot|gemini|cursor)"
ATTRIBUTION = [
    re.compile(rf"^\s*co-authored-by:.*{VENDORS}", re.I | re.M),
    re.compile(r"^\s*claude-session:", re.I | re.M),
    re.compile(rf"\b(generated|written|created) (with|by) \W*{VENDORS}", re.I),
    re.compile(r"claude\.(com|ai)/(claude-)?code", re.I),
    re.compile("\U0001F916"),
]


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def attribution(text):
    return [m.group(0).strip() for p in ATTRIBUTION for m in p.finditer(text)]


def check_files():
    problems = [f"tracked but ignored (data?): {f}"
                for f in git("ls-files", "-ci", "--exclude-standard").splitlines()]
    for f in git("ls-files", "-z").split("\0"):
        if not f:
            continue
        try:
            text = open(f, encoding="utf-8").read()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        if f.endswith(".ipynb") and any(c.get("outputs") for c in json.loads(text).get("cells", [])):
            problems.append(f"notebook has cell outputs: {f}")
        problems += [f"attribution in {f}: {a}" for a in attribution(text)]
    return problems


def check_commits(rev_range):
    problems = []
    log = git("log", "--format=%H%x00%B%x01", rev_range)
    for entry in log.split("\x01"):
        sha, _, body = entry.strip().partition("\x00")
        problems += [f"attribution in commit {sha[:9]}: {a}" for a in attribution(body)]
    return problems


def check_message(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    return [f"attribution: {a}" for a in attribution(text)]


def main(argv):
    mode, rest = argv[0], argv[1:]
    if mode == "files":
        problems = check_files()
    elif mode == "commits":
        problems = check_commits(rest[0] if rest else "HEAD")
    elif mode == "message":
        problems = check_message(rest[0])
    else:
        sys.exit(__doc__)
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
