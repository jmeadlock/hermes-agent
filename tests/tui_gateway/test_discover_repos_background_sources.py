"""Repo discovery over a real store: background sessions never cost a git probe."""

from __future__ import annotations

import os

import pytest

from persistence_assembly import open_persistence, profile_scope
from tests.fixtures.storage_seed import seed_session
from tui_gateway import git_probe, server


@pytest.fixture
def probed(monkeypatch):
    """Every cwd handed to git, answered by a cheap ``.git`` check."""
    seen: set[str] = set()

    def run_git(cwd, *_args):
        seen.add(str(cwd))
        return str(cwd) if os.path.isdir(os.path.join(cwd, ".git")) else ""

    git_probe.invalidate()
    monkeypatch.setattr(git_probe, "run_git", run_git)
    yield seen
    git_probe.invalidate()


def test_background_session_cwds_are_neither_probed_nor_listed(tmp_path, probed):
    home = tmp_path / "home"
    home.mkdir()
    dirs = {}
    for source in ("cli", "oneshot", "cron", "kanban"):
        dirs[source] = tmp_path / f"{source}-repo"
        (dirs[source] / ".git").mkdir(parents=True)

    with open_persistence(profile_scope(home=home)) as store:
        for source, cwd in dirs.items():
            seed_session(store, f"{source}-session", source, cwd=str(cwd))
        # A background run inside a repo the user chats in must not hide that repo.
        seed_session(store, "oneshot-in-cli-repo", "oneshot", cwd=str(dirs["cli"]))
        repos = server._discover_repos_payload(None, backfill=False, include_cached=False, persistence=store)

    assert probed == {str(dirs["cli"])}
    assert [(r["root"], r["sessions"]) for r in repos] == [(str(dirs["cli"]), 1)]
