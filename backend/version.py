"""The rule: no test call unless the running code is on GitHub.

Every call is stamped with the commit it ran on, so anyone can see exactly what
was being tested. Docs may be edited freely; only backend/ and frontend/ count.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ("backend", "frontend")


class Blocked(Exception):
    """Why a call may not be played now, in words for the tester."""


def git(*args, timeout=30):
    try:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise Blocked("Git is not installed, so I cannot tell which code this is.")
    except subprocess.TimeoutExpired:
        raise Blocked(f"git {args[0]} took too long. Check your connection and try again.")
    if done.returncode:
        raise Blocked(f"git {args[0]} failed: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def _uncommitted():
    return git("status", "--porcelain", "--untracked-files=all", "--", *CODE)


def check():
    """The commit this code is, once it is known to be on GitHub. Raises Blocked otherwise."""
    if changed := _uncommitted():
        raise Blocked(f"These changes are not committed:\n{changed}\n\nCommit and push them, then start again.")
    repo = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", git("remote", "get-url", "origin"))
    if not repo:
        raise Blocked("The remote called origin is not a GitHub repository.")
    git("fetch", "--quiet", "origin")
    commit = git("rev-parse", "HEAD")
    branches = [b.strip() for b in git("branch", "-r", "--contains", commit, "--format=%(refname:short)").splitlines()]
    branches = [b.removeprefix("origin/") for b in branches if b.startswith("origin/") and b != "origin/HEAD"]
    if not branches:
        raise Blocked(f"Commit {commit[:7]} is not on GitHub yet. Run git push, then start again.")
    here = git("branch", "--show-current")
    return {"commit": commit, "branch": here if here in branches else branches[0], "repo": repo[1],
            "message": git("log", "-1", "--format=%s"), "committed_at": git("log", "-1", "--format=%cI")}


def still(code):
    """Before each call: the files are still the ones the server started with."""
    if _uncommitted() or git("rev-parse", "HEAD") != code["commit"]:
        raise Blocked("The code changed after the game server started. Commit, push and restart the server. If an update is being deployed, try again in a minute.")


def page(code, built, origin):
    """The page in the browser must be the same code too. It may be on Vercel, or an old tab."""
    if built == "dev":              # npm run dev serves the files on this machine, which still() has checked
        if re.fullmatch(r"https?://(localhost|127\.0\.0\.1)(:\d+)?", origin or ""):
            return code["commit"]
        raise Blocked("This page is a development copy from another machine.")
    if not isinstance(built, str) or not re.fullmatch(r"[0-9a-f]{40}", built):
        raise Blocked("This page was built from code that was not committed. Build the frontend again after committing.")
    if built != code["commit"]:
        try:
            changed = git("diff", "--name-only", built, code["commit"], "--", "frontend")
        except Blocked:
            raise Blocked(f"This page is from commit {built[:7]}, which the game server does not have yet. If an update is being deployed, try again in a minute. Otherwise update the server.")
        if changed:
            raise Blocked(f"This page is from commit {built[:7]} but the server runs {code['commit'][:7]}, and the frontend differs. "
                          "Reload the page. If an update is being deployed, wait a minute first.")
    return built
