"""Check that both lockfiles stamp the same version as the packages they lock.

`uv.lock` records a version for every workspace member, and
`apps/web/package-lock.json` records the web app's twice. release-please stamps
them through path expressions in its config (T-0113), and an expression that no
longer matches only logs a warning there. Before that the stamp was made by
hand: on 2026-09-19 `uv.lock` still said ``0.3.0`` while the packages, the tag
and PyPI had all moved to ``0.3.1`` (T-0087).

`AGENTS.md` requires the tag to stamp the version in every file that carries it.
This is that check for the lockfiles. The test suite runs it on this tree, and
`publish.yml` runs it before the build, so a stale lock stops a release rather
than riding along in it.

The moment to notice is *before* the release pull request is merged, which is
where its CI run fails. After that no stamp can reach the tag any more: the tag
is created at the release commit, so a lock fixed after the merge never gets
into it and the release is refused at this very gate, permanently (T-0090)::

    uv run --no-project python scripts/check_lock_version.py        # the packages
    uv run --no-project python scripts/check_lock_version.py v0.4.1 # a tag too

``--no-project`` is not optional. A bare ``uv run`` syncs the project first,
and that rewrites ``uv.lock`` to match the manifests -- so the check reads a
lock uv has just repaired and reports success for a tree that was stale a
moment earlier. Measured 2026-09-20 on a deliberately stale lock: ``uv run``
exited 0 and left the lock rewritten, ``uv run --no-project`` exited 1 and left
it alone (T-0091).

Exit codes: ``0`` the versions agree, ``1`` they do not, ``2`` the check could
not be run.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "uv.lock"
WEB_LOCK = ROOT / "apps" / "web" / "package-lock.json"
# The repository carries one version for everything, so any workspace member
# answers the question "what version is this tree?". capstat-core is the one
# that gets published, which makes it the natural anchor.
ANCHOR = ROOT / "packages" / "capstat-core" / "pyproject.toml"

EXIT_MISMATCH = 1
EXIT_UNAVAILABLE = 2


class CheckUnavailable(Exception):
    """The check could not be carried out; this is not a verdict."""


def _load(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise CheckUnavailable(f"cannot read {path.relative_to(ROOT)}: {exc}") from exc


def anchor_version() -> str:
    project = _load(ANCHOR).get("project")
    if isinstance(project, dict):
        version = project.get("version")
        if isinstance(version, str):
            return version
    raise CheckUnavailable(f"no project.version in {ANCHOR.relative_to(ROOT)}")


def locked_versions() -> dict[str, str]:
    """The version the lock records for each workspace member.

    A workspace member is a package the lock points back at this tree for
    (``source = { editable = ... }``); everything else comes from an index and
    has nothing to do with our version.
    """
    packages = _load(LOCK).get("package")
    if not isinstance(packages, list):
        raise CheckUnavailable("uv.lock has no package list")
    found = {
        str(entry["name"]): str(entry["version"])
        for entry in packages
        if isinstance(entry, dict)
        and "editable" in (entry.get("source") or {})
        and "name" in entry
        and "version" in entry
    }
    if not found:
        raise CheckUnavailable("uv.lock records no workspace members")
    return found


def web_lock_versions() -> dict[str, str]:
    """The two places where npm's lock records the web app's own version."""
    try:
        data = json.loads(WEB_LOCK.read_text(encoding="utf-8"))
        return {
            "version": str(data["version"]),
            'packages[""].version': str(data["packages"][""]["version"]),
        }
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CheckUnavailable(
            f"cannot read the version in {WEB_LOCK.relative_to(ROOT)}: {exc!r}"
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check the lockfiles against the version the packages declare.",
    )
    parser.add_argument(
        "tag",
        nargs="?",
        help="also require this tag's version, e.g. v0.4.0 (or 0.4.0)",
    )
    args = parser.parse_args(argv)

    try:
        expected = anchor_version()
        locked = locked_versions()
        web = web_lock_versions()
    except CheckUnavailable as exc:
        print(f"COULD NOT CHECK: {exc}", file=sys.stderr)
        return EXIT_UNAVAILABLE

    failures: list[str] = []
    if args.tag:
        # The tag comes from outside the tree, so it is the only anchor that can
        # disagree with everything in it -- which is exactly when it matters.
        wanted = str(args.tag).removeprefix("v")
        if wanted != expected:
            failures.append(
                f"tag {args.tag} expects {wanted}, "
                f"{ANCHOR.relative_to(ROOT)} says {expected}"
            )

    # Against the manifests, not the tag: `uv lock` writes what the manifests
    # say. Compared with a mistyped tag every member looked stale, and the hint
    # below sent the operator to run a command that changes nothing (T-0113).
    stale = {name: version for name, version in locked.items() if version != expected}
    for name, version in sorted(stale.items()):
        failures.append(f"uv.lock has {name} {version}, expected {expected}")
    web_stale = {place: v for place, v in web.items() if v != expected}
    for place, version in web_stale.items():
        failures.append(
            f"{WEB_LOCK.relative_to(ROOT)} has {place} {version}, expected {expected}"
        )

    if failures:
        print("The versions do not all agree:")
        for failure in failures:
            print(f"  {failure}")
        if stale:
            print("\nRun `uv lock` and commit the result.")
        if web_stale:
            print("\nRun `npm install --package-lock-only` in apps/web and commit it.")
        return EXIT_MISMATCH

    members = ", ".join(sorted(locked))
    print(f"uv.lock: {members} all at {expected}")
    print(f"{WEB_LOCK.relative_to(ROOT)}: at {expected}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
