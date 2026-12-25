"""The two scripts that stand in front of an irreversible upload (T-0113).

A PyPI version can never be reused, so a gate that waves a wrong release
through costs a version, and one that gives wrong advice costs a release day.
Both scripts were only ever exercised by hand. Nothing here touches the network:
the lock check runs on small trees written to a temporary folder, the PyPI
check on the functions that turn answers into a verdict.
"""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import urllib.error
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


lock_check = _load("check_lock_version")
pypi_check = _load("verify_pypi_release")


# ---------------------------------------------------------------------------
# check_lock_version
# ---------------------------------------------------------------------------


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A workspace at 1.2.3 whose lock agrees, next to a third-party package."""
    anchor = tmp_path / "pyproject.toml"
    anchor.write_text('[project]\nname = "capstat-core"\nversion = "1.2.3"\n')
    _write_lock(tmp_path, core="1.2.3", api="1.2.3")
    monkeypatch.setattr(lock_check, "ROOT", tmp_path)
    monkeypatch.setattr(lock_check, "LOCK", tmp_path / "uv.lock")
    monkeypatch.setattr(lock_check, "ANCHOR", anchor)
    return tmp_path


def _write_lock(root: Path, *, core: str, api: str) -> None:
    entries = [
        ("capstat-core", core, '{ editable = "packages/capstat-core" }'),
        ("capstat-api", api, '{ editable = "apps/api" }'),
        ("numpy", "2.4.6", '{ registry = "https://pypi.org/simple" }'),
    ]
    root.joinpath("uv.lock").write_text(
        "".join(
            f'[[package]]\nname = "{name}"\nversion = "{version}"\n'
            f"source = {source}\n\n"
            for name, version, source in entries
        )
    )


HINT = "Run `uv lock`"


@pytest.mark.parametrize("argv", [[], ["v1.2.3"], ["1.2.3"]])
def test_an_agreeing_lock_passes(
    tree: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    assert lock_check.main(argv) == 0
    out = capsys.readouterr().out
    assert "capstat-api, capstat-core all at 1.2.3" in out
    assert "numpy" not in out


def test_one_stale_member_fails_and_uv_lock_is_the_remedy(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_lock(tree, core="1.2.3", api="1.2.2")
    assert lock_check.main(["v1.2.3"]) == 1
    out = capsys.readouterr().out
    assert "uv.lock has capstat-api 1.2.2, expected 1.2.3" in out
    assert "capstat-core 1.2.3, expected" not in out
    assert HINT in out


def test_a_wrong_tag_fails_without_sending_anyone_to_uv_lock(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lock is right and the tag is not; `uv lock` would change nothing."""
    assert lock_check.main(["v1.2.4"]) == 1
    out = capsys.readouterr().out
    assert "tag v1.2.4 expects 1.2.4" in out
    assert HINT not in out


def test_a_wrong_tag_does_not_hide_a_stale_lock(
    tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Tag and lock agree with each other and not with the packages: the wheel
    would be built as 1.2.3 under a tag that says 1.2.4."""
    _write_lock(tree, core="1.2.4", api="1.2.4")
    assert lock_check.main(["v1.2.4"]) == 1
    out = capsys.readouterr().out
    assert "tag v1.2.4 expects 1.2.4" in out
    assert "uv.lock has capstat-core 1.2.4, expected 1.2.3" in out
    assert HINT in out


@pytest.mark.parametrize("content", [None, "not toml [", "", 'package = "x"\n'])
def test_an_unreadable_lock_is_not_a_verdict(tree: Path, content: str | None) -> None:
    lock = tree / "uv.lock"
    if content is None:
        lock.unlink()
    else:
        lock.write_text(content)
    assert lock_check.main([]) == 2


# ---------------------------------------------------------------------------
# verify_pypi_release
# ---------------------------------------------------------------------------

TAGGED = {"__init__.py": b"a", "rules.py": b"b", "py.typed": b""}


def test_identical_trees_agree() -> None:
    report = pypi_check.compare(TAGGED, dict(TAGGED))
    assert report.failures == []
    assert any("3/3 files identical" in line for line in report.lines)


@pytest.mark.parametrize(
    ("installed", "named"),
    [
        ({"__init__.py": b"a", "rules.py": b"b"}, "missing: py.typed"),
        ({**TAGGED, "extra.py": b"x"}, "unexpected: extra.py"),
        ({**TAGGED, "rules.py": b"B"}, "differs: rules.py"),
    ],
)
def test_every_kind_of_difference_fails_and_is_named(
    installed: dict[str, bytes], named: str
) -> None:
    failures = pypi_check.compare(TAGGED, installed).failures
    assert any(named in line for line in failures)


def test_the_installed_tree_is_read_without_its_bytecode(tmp_path: Path) -> None:
    (tmp_path / "sub" / "__pycache__").mkdir(parents=True)
    (tmp_path / "a.py").write_bytes(b"1")
    (tmp_path / "sub" / "b.py").write_bytes(b"2")
    (tmp_path / "sub" / "__pycache__" / "b.pyc").write_bytes(b"3")
    assert pypi_check.installed_sources(tmp_path) == {"a.py": b"1", "sub/b.py": b"2"}


def _published(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    artifacts: tuple[str, ...] = ("bdist_wheel", "sdist"),
    dunder: str = "1.2.3",
    metadata: str = "1.2.3",
    installed: dict[str, bytes] = TAGGED,
) -> None:
    """Stand-ins for the four answers that need git, PyPI or an environment."""
    answers: dict[str, Any] = {
        "resolve_tag": lambda tag: "0" * 40,
        "tag_sources": lambda tag: TAGGED,
        "pypi_artifacts": lambda version, **_: list(artifacts),
        "install_into": lambda env, version, **_: tmp_path / "python",
        "installed_state": lambda python: (tmp_path, dunder, metadata),
        "installed_sources": lambda directory: installed,
    }
    for name, answer in answers.items():
        monkeypatch.setattr(pypi_check, name, answer)


def test_a_faithful_release_is_verified(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _published(monkeypatch, tmp_path)
    assert pypi_check.main(["v1.2.3"]) == 0
    assert "byte-identical to v1.2.3" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("wrong", "said"),
    [
        ({"artifacts": ("bdist_wheel",)}, "PyPI serves no sdist"),
        ({"artifacts": ("sdist",)}, "PyPI serves no bdist_wheel"),
        ({"dunder": "1.2.2"}, "__version__ is 1.2.2, expected 1.2.3"),
        ({"metadata": "1.2.2"}, "installed metadata is 1.2.2"),
        ({"installed": {**TAGGED, "rules.py": b"B"}}, "differs: rules.py"),
    ],
)
def test_one_wrong_answer_fails_the_release(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    wrong: dict[str, Any],
    said: str,
) -> None:
    _published(monkeypatch, tmp_path, **wrong)
    assert pypi_check.main(["1.2.3"]) == 1
    assert said in capsys.readouterr().out


def test_not_being_able_to_look_is_not_a_pass(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _published(monkeypatch, tmp_path)

    def offline(*_: object, **__: object) -> None:
        raise pypi_check.CheckUnavailable("no network")

    monkeypatch.setattr(pypi_check, "install_into", offline)
    assert pypi_check.main(["1.2.3"]) == 2
    assert "COULD NOT VERIFY: no network" in capsys.readouterr().err


class _Clock:
    """Time that passes only when somebody sleeps."""

    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_the_index_is_asked_again_until_it_answers_or_the_budget_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = _Clock()
    monkeypatch.setattr(pypi_check, "time", clock)
    calls = 0

    def urlopen(url: str, timeout: float) -> io.BytesIO:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise urllib.error.URLError("404")
        return io.BytesIO(json.dumps({"urls": [{"packagetype": "sdist"}]}).encode())

    monkeypatch.setattr(pypi_check.urllib.request, "urlopen", urlopen)
    assert pypi_check.pypi_artifacts("1.2.3", deadline=100, delay=30) == ["sdist"]
    assert (calls, clock.now) == (3, 60.0)

    calls = -1000
    with pytest.raises(pypi_check.CheckUnavailable, match="did not answer"):
        pypi_check.pypi_artifacts("1.2.3", deadline=160, delay=30)
    assert clock.now <= 160


def test_the_install_is_retried_from_a_clean_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clock = _Clock()
    monkeypatch.setattr(pypi_check, "time", clock)
    env = tmp_path / "venv"
    attempts = 0

    def install_once(env_dir: Path, version: str) -> Path:
        nonlocal attempts
        attempts += 1
        env_dir.mkdir()  # fails if the previous attempt was left in place
        if attempts < 3:
            raise pypi_check.CheckUnavailable("not there yet")
        return env_dir / "python"

    monkeypatch.setattr(pypi_check, "_install_once", install_once)
    python = pypi_check.install_into(env, "1.2.3", deadline=100, delay=30)
    assert python == env / "python"
    attempts = -1000
    with pytest.raises(pypi_check.CheckUnavailable, match="not there yet"):
        pypi_check.install_into(env, "1.2.3", deadline=160, delay=30)
