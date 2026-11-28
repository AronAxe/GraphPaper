"""Validate a release request before the existing build and publication gates."""
from __future__ import annotations

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib


ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")


def verify_request_change(root: Path, before: str, head: str) -> None:
    """Do not let a stale request publish when GitHub skips path filtering."""
    for revision in (before, head):
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision) or revision == "0" * 40:
            raise ValueError("A release request needs an existing before and head commit.")
    try:
        checked_out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        if checked_out != head:
            raise ValueError("The checked-out source is not the release event's commit.")
        change = subprocess.run(
            ["git", "diff", "--quiet", before, head, "--", ".github/release-request.json"],
            cwd=root, check=False, capture_output=True, text=True,
        )
        if change.returncode != 1:
            raise ValueError("This push did not change the release request, or its history could not be verified.")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("Cannot verify the release request's commit history.") from exc


def resolve_release(root: Path, event_name: str, ref: str) -> dict[str, str]:
    """Return a validated publication target, or an explicit build-only result."""
    try:
        module = ast.parse((root / "graphpaper/__init__.py").read_text(encoding="utf-8"))
        assignments = [
            node.value for node in module.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets)
        ]
        if len(assignments) != 1:
            raise ValueError("The application must declare exactly one version.")
        version = ast.literal_eval(assignments[0])
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            raise ValueError("Release versions must have the form X.Y.Z without leading zeroes.")
        project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        if project.get("project", {}).get("version") != version:
            raise ValueError("Application and package versions do not match.")
        if not (root / "docs" / f"RELEASE-{version}.md").is_file():
            raise ValueError("Release notes are missing for the application version.")

        tag = f"v{version}"
        publish = False
        if event_name in {"push", "workflow_dispatch"} and ref.startswith("refs/tags/"):
            if ref != f"refs/tags/{tag}":
                raise ValueError("Release tag does not match the application version.")
            publish = True
        elif event_name == "push" and ref == "refs/heads/main":
            request = json.loads((root / ".github/release-request.json").read_text(encoding="utf-8"))
            if not isinstance(request, dict) or set(request) != {"version"} or request["version"] != version:
                raise ValueError("The release request must contain only the current application version.")
            publish = True
        elif event_name == "workflow_dispatch" and ref.startswith("refs/heads/") and ref != "refs/heads/":
            pass  # Preserve manual branch builds without publishing them.
        else:
            raise ValueError("This event and ref are not an authorized release or manual build context.")
    except (OSError, SyntaxError, tomllib.TOMLDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot validate release metadata: {exc}") from exc

    return {"version": version, "tag": tag if publish else "", "publish": "true" if publish else "false"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    event_name, ref = os.environ.get("GITHUB_EVENT_NAME", ""), os.environ.get("GITHUB_REF", "")
    result = resolve_release(ROOT, event_name, ref)
    if event_name == "push" and ref == "refs/heads/main":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        verify_request_change(ROOT, event.get("before"), os.environ.get("GITHUB_SHA", ""))
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as handle:
            for key, value in result.items():
                handle.write(f"{key}={value}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
