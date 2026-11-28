"""A release requires matching source metadata and an authorized workflow context."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from scripts.release_metadata import resolve_release, verify_request_change


VERSION = "0.8.1"
NO_REQUEST = object()


def release_root(
    root: Path,
    *,
    app_version: str = VERSION,
    project_version: str = VERSION,
    notes: bool = True,
    request=NO_REQUEST,
) -> Path:
    (root / "graphpaper").mkdir()
    (root / "graphpaper" / "__init__.py").write_text(
        f"__version__ = {app_version!r}\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        "[project]\nname = 'graphpaper-studio'\nversion = "
        + json.dumps(project_version)
        + "\n",
        encoding="utf-8",
    )
    (root / "docs").mkdir()
    if notes:
        (root / "docs" / f"RELEASE-{VERSION}.md").write_text(
            "# GraphPaper 0.8.1\n\nHumanizer update.\n", encoding="utf-8"
        )
    if request is not NO_REQUEST:
        (root / ".github").mkdir()
        (root / ".github" / "release-request.json").write_text(
            json.dumps(request), encoding="utf-8"
        )
    return root


def test_main_push_publishes_only_the_matching_explicit_release_request(tmp_path):
    root = release_root(tmp_path, request={"version": VERSION})
    assert resolve_release(root, "push", "refs/heads/main") == {
        "version": VERSION,
        "tag": "v" + VERSION,
        "publish": "true",
    }


@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
def test_matching_tag_publishes_without_a_release_request(tmp_path, event):
    root = release_root(tmp_path)
    assert resolve_release(root, event, "refs/tags/v" + VERSION) == {
        "version": VERSION,
        "tag": "v" + VERSION,
        "publish": "true",
    }


@pytest.mark.parametrize("ref", ["refs/heads/main", "refs/heads/feat/humanizer"])
def test_manual_branch_build_cannot_publish_even_with_a_matching_request(tmp_path, ref):
    root = release_root(tmp_path, request={"version": VERSION})
    assert resolve_release(root, "workflow_dispatch", ref) == {
        "version": VERSION,
        "tag": "",
        "publish": "false",
    }


def test_main_push_requires_a_release_request(tmp_path):
    root = release_root(tmp_path)
    with pytest.raises(ValueError):
        resolve_release(root, "push", "refs/heads/main")


@pytest.mark.parametrize(
    "request_data",
    [
        {"version": "0.8.0"},
        {"version": "v0.8.1"},
        {"version": VERSION, "publish": True},
        {},
        {"version": None},
        {"version": 0.8},
        {"version": True},
        [VERSION],
        VERSION,
        None,
    ],
)
def test_main_push_rejects_stale_or_invalid_request_shapes(tmp_path, request_data):
    root = release_root(tmp_path, request=request_data)
    with pytest.raises(ValueError):
        resolve_release(root, "push", "refs/heads/main")


def test_main_push_rejects_malformed_request_json(tmp_path):
    root = release_root(tmp_path, request={"version": VERSION})
    (root / ".github" / "release-request.json").write_text(
        '{"version": "0.8.1",', encoding="utf-8"
    )
    with pytest.raises(ValueError):
        resolve_release(root, "push", "refs/heads/main")


@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
@pytest.mark.parametrize("ref", ["refs/tags/v0.8.0", "refs/tags/0.8.1", "refs/tags/v0.8.1-rc1"])
def test_tag_must_match_the_exact_application_version(tmp_path, event, ref):
    root = release_root(tmp_path, request={"version": VERSION})
    with pytest.raises(ValueError):
        resolve_release(root, event, ref)


@pytest.mark.parametrize(
    ("event", "ref"),
    [
        ("push", "refs/heads/feature"),
        ("pull_request", "refs/pull/16/merge"),
        ("pull_request", "refs/heads/main"),
        ("schedule", "refs/heads/main"),
        ("workflow_run", "refs/heads/main"),
        ("workflow_dispatch", "main"),
        ("workflow_dispatch", "refs/heads/"),
        ("workflow_dispatch", "refs/pull/16/merge"),
        ("push", ""),
    ],
)
def test_unsupported_context_cannot_authorize_a_release(tmp_path, event, ref):
    root = release_root(tmp_path, request={"version": VERSION})
    with pytest.raises(ValueError):
        resolve_release(root, event, ref)


@pytest.mark.parametrize("app_version,project_version", [(VERSION, "0.8.2"), ("0.8.2", VERSION)])
def test_application_and_package_versions_must_agree(tmp_path, app_version, project_version):
    root = release_root(tmp_path, app_version=app_version, project_version=project_version)
    with pytest.raises(ValueError):
        resolve_release(root, "workflow_dispatch", "refs/heads/main")


@pytest.mark.parametrize(
    "version",
    ["0.8", "v0.8.1", "-1.8.1", "0.8.1rc1", "0.8.1+build", "0.8.1\npublish=true"],
)
def test_versions_are_plain_nonnegative_numeric_triplets(tmp_path, version):
    root = release_root(tmp_path, app_version=version, project_version=version)
    with pytest.raises(ValueError):
        resolve_release(root, "workflow_dispatch", "refs/heads/main")


@pytest.mark.parametrize("event,ref", [("push", "refs/tags/v0.8.1"), ("workflow_dispatch", "refs/heads/main")])
def test_notes_are_required_for_publication_and_manual_builds(tmp_path, event, ref):
    root = release_root(tmp_path, notes=False)
    with pytest.raises(ValueError):
        resolve_release(root, event, ref)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True, stderr=subprocess.PIPE
    ).strip()


@pytest.fixture
def release_git(tmp_path):
    root = release_root(tmp_path, request={"version": "0.8.0"})
    git(root, "init", "--quiet")
    git(root, "config", "user.name", "GraphPaper release test")
    git(root, "config", "user.email", "release-test@example.invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "Initial source")
    return root, git(root, "rev-parse", "HEAD")


def commit_request(root: Path) -> str:
    (root / ".github" / "release-request.json").write_text(
        json.dumps({"version": VERSION}), encoding="utf-8"
    )
    git(root, "add", ".github/release-request.json")
    git(root, "commit", "--quiet", "-m", "Request current release")
    return git(root, "rev-parse", "HEAD")


def commit_other_file(root: Path) -> str:
    (root / "README.md").write_text("# GraphPaper\n", encoding="utf-8")
    git(root, "add", "README.md")
    git(root, "commit", "--quiet", "-m", "Update documentation")
    return git(root, "rev-parse", "HEAD")


def test_main_release_requires_a_request_change_in_the_actual_push(release_git):
    root, before = release_git
    head = commit_request(root)
    assert verify_request_change(root, before, head) is None


def test_unrelated_push_cannot_reuse_an_existing_release_request(release_git):
    root, _ = release_git
    before = commit_request(root)
    head = commit_other_file(root)
    with pytest.raises(ValueError):
        verify_request_change(root, before, head)


def test_checkout_must_match_the_head_that_requested_the_release(release_git):
    root, before = release_git
    requested_head = commit_request(root)
    commit_other_file(root)
    with pytest.raises(ValueError):
        verify_request_change(root, before, requested_head)


@pytest.mark.parametrize(
    "bad_revision",
    ["", "0" * 40, "HEAD~1", "1234567", "g" * 40, "f" * 40],
)
@pytest.mark.parametrize("field", ["before", "head"])
def test_request_change_requires_real_full_nonzero_commit_ids(release_git, bad_revision, field):
    root, before = release_git
    head = commit_request(root)
    with pytest.raises(ValueError):
        verify_request_change(
            root,
            bad_revision if field == "before" else before,
            bad_revision if field == "head" else head,
        )


def test_empty_push_range_does_not_request_another_release(release_git):
    root, _ = release_git
    head = commit_request(root)
    with pytest.raises(ValueError):
        verify_request_change(root, head, head)
