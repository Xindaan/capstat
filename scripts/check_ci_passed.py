"""Check that CI passed on the commit a release tag points at.

``publish`` is started by hand, and a PyPI version can never be reused. Until
0.5.0 nothing asked whether the tagged commit had passed its tests: `publish`
for 0.5.0 was started a minute after the merge, while CI was still running. This
script is that question. ``publish.yml`` asks it before anything is built.

The tag sits on the merge commit of the release pull request, on ``main``, and
the push to ``main`` runs CI on exactly that commit. So every check named in
``REQUIRED`` has to be there, finished, and successful. Missing, still running,
skipped, cancelled and neutral all count as not passed: none of them says that
the tests ran and were green.

A name can have several runs on one commit, after a re-run or when CI was
started by hand for the tag. The newest one decides, in both directions.

Usage::

    uv run --no-project python scripts/check_ci_passed.py v0.6.0

Stdlib only. ``GITHUB_TOKEN`` is used when it is set (it needs ``checks: read``);
a public repository answers without one too, more slowly rationed.

Exit codes: ``0`` every required check passed, ``1`` at least one did not, ``2``
the question could not be asked -- unknown tag, no network, an answer that is
not complete. A 2 is not a pass.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "Xindaan/capstat"
API = "https://api.github.com/repos/{repository}/commits/{sha}/check-runs"
PAGE_SIZE = 100

# The checks that must be green, by the name GitHub shows. This is every job of
# ci.yml; scripts/tests/test_release_gates.py fails when the two drift apart.
REQUIRED = (
    "test (py3.11)",
    "test (py3.12)",
    "test (py3.13)",
    "declared dependency floor",
    "docs",
    "images",
    "web",
)

# Any app may report a check under any name; only GitHub Actions runs ci.yml.
APP = "github-actions"

EXIT_NOT_PASSED = 1
EXIT_UNAVAILABLE = 2


class CheckUnavailable(Exception):
    """The question could not be asked; this is not a verdict."""


def _git(*args: str) -> str | None:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def resolve_tag(tag: str) -> str:
    """The commit a tag points at, fetching the tag if this clone lacks it.

    Always through ``refs/tags/``: a branch of the same name is not a release.
    """
    ref = f"refs/tags/{tag}"
    sha = _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if not sha:
        _git("fetch", "--quiet", "--no-tags", "origin", f"{ref}:{ref}")
        sha = _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if not sha:
        raise CheckUnavailable(f"there is no tag {tag}")
    return sha


def _get(url: str) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "capstat-release-check",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except (OSError, ValueError) as exc:
        raise CheckUnavailable(f"GitHub did not answer: {exc}") from exc


def check_runs(sha: str, repository: str = REPOSITORY) -> list[dict[str, Any]]:
    """Every check run on a commit, across all pages of the answer."""
    url = API.format(repository=repository, sha=sha)
    runs: list[dict[str, Any]] = []
    page = 1
    while True:
        answer = _get(f"{url}?filter=latest&per_page={PAGE_SIZE}&page={page}")
        try:
            total, batch = int(answer["total_count"]), list(answer["check_runs"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckUnavailable("GitHub's answer has no check runs in it") from exc
        runs.extend(batch)
        if len(runs) >= total:
            return runs
        if not batch:
            raise CheckUnavailable(f"GitHub listed {len(runs)} of {total} check runs")
        page += 1


def verdicts(runs: list[dict[str, Any]]) -> dict[str, str]:
    """For each required check: ``success``, or the reason it is not one."""
    result: dict[str, str] = {}
    for name in REQUIRED:
        mine = [
            run
            for run in runs
            if run.get("name") == name and (run.get("app") or {}).get("slug") == APP
        ]
        if not mine:
            result[name] = "missing"
            continue
        newest = max(mine, key=lambda run: int(run["id"]))
        if newest.get("status") != "completed":
            result[name] = f"not finished ({newest.get('status')})"
        else:
            result[name] = str(newest.get("conclusion"))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check that CI passed on the commit a release tag points at.",
    )
    parser.add_argument("tag", help="release tag, e.g. v0.6.0")
    args = parser.parse_args(argv)

    try:
        sha = resolve_tag(args.tag)
        found = verdicts(check_runs(sha))
    except CheckUnavailable as exc:
        print(f"COULD NOT CHECK: {exc}", file=sys.stderr)
        return EXIT_UNAVAILABLE

    print(f"{args.tag} is commit {sha}")
    for name, verdict in found.items():
        print(f"  {'ok  ' if verdict == 'success' else 'STOP'} {name}: {verdict}")

    failed = {name: v for name, v in found.items() if v != "success"}
    if not failed:
        print("Every required check passed.")
        return 0
    print(f"\n{len(failed)} of {len(found)} required checks have not passed.")
    if any(v.startswith("not finished") for v in failed.values()):
        print("Wait for CI on this commit, then start publish again.")
    if "missing" in failed.values():
        print(f"Start the CI workflow by hand for {args.tag}: Actions > CI > Run.")
    if any(v != "missing" and not v.startswith("not ") for v in failed.values()):
        print("Look at the CI run. If the commit itself is broken, the version is")
        print("spent: fix it on main and release the next one.")
    return EXIT_NOT_PASSED


if __name__ == "__main__":
    sys.exit(main())
