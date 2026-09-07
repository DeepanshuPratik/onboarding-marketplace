#!/usr/bin/env python3
"""Refuse anything that does not belong in this marketplace.

This runs on every pull request, and it is the only thing standing between a
stranger's JSON and a `bindsym` line in someone's window-manager config. It is
deliberately strict: a submission that is merely *unusual* is rejected, because
the cost of being wrong here is a config file the app writes on someone else's
machine.

What it cannot do is judge whether a workflow is honest — whether "Open a
terminal" really is that desktop's terminal shortcut. That is what human review
is for, and why every pull request is merged by a person.

Two things are checked here and one is checked elsewhere:

  * the **layout** — where files sit and what they may be named;
  * the **shape** of each JSON, against schema/workflow.schema.json;
  * the **key_ids**, by the app itself, in the second CI job. Reimplementing
    that parser in Python would be a second source of truth for the one rule
    that really matters, and it would drift.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover - CI installs it
    print("error: jsonschema is not installed (pip install jsonschema)", file=sys.stderr)
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "workflow.schema.json"
WORKFLOWS = ROOT / "workflows"

# Directories a pull request may add at the top level. Anything else is either a
# mistake or someone putting code in a content repository.
ALLOWED_TOP_LEVEL = {"workflows", "docs", "schema", "ci", ".github", ".git"}
ALLOWED_TOP_FILES = {"README.md", "LICENSE", ".gitignore", "index.json"}

# Desktop ids and workflow ids both become path segments — in this repo, in a
# URL, and on the machine of anyone who installs. Keep them boring.
ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}

# Assets are fetched by everyone who clones, forever. A workflow is a teaching
# aid, not a gallery.
MAX_ASSET_BYTES = 600 * 1024
MAX_WORKFLOW_ASSETS = 8

problems: list[str] = []


def short(message: str, limit: int = 160) -> str:
    """One line, bounded.

    jsonschema quotes the offending value back at you, which for "too many
    workflows" is both entire workflows — several thousand characters of CI log
    that buries the one sentence a submitter needs to read.
    """
    flat = " ".join(message.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def fail(path: Path, message: str) -> None:
    problems.append(f"{path.relative_to(ROOT)}: {message}")


def check_top_level() -> None:
    for entry in ROOT.iterdir():
        if entry.name in ALLOWED_TOP_LEVEL or entry.name in ALLOWED_TOP_FILES:
            continue
        fail(entry, "unexpected top-level entry; this repository holds workflows, "
                    "the site, the schema and its CI, and nothing else")


def check_assets(workflow_dir: Path) -> set[str]:
    """Returns the asset paths present, as they would be written in JSON."""
    assets_dir = workflow_dir / "assets"
    if not assets_dir.exists():
        return set()
    if not assets_dir.is_dir():
        fail(assets_dir, "'assets' must be a directory")
        return set()

    present: set[str] = set()
    count = 0
    for entry in sorted(assets_dir.iterdir()):
        if entry.is_dir():
            fail(entry, "assets/ is flat; no subdirectories")
            continue
        if entry.suffix.lower() not in ASSET_SUFFIXES:
            fail(entry, f"not an image ({', '.join(sorted(ASSET_SUFFIXES))} only)")
            continue
        size = entry.stat().st_size
        if size > MAX_ASSET_BYTES:
            fail(entry, f"{size // 1024} KB exceeds the {MAX_ASSET_BYTES // 1024} KB "
                        "budget; everything here is cloned by everyone, forever")
        count += 1
        present.add(f"assets/{entry.name}")

    if count > MAX_WORKFLOW_ASSETS:
        fail(assets_dir, f"{count} images; at most {MAX_WORKFLOW_ASSETS} per workflow")
    return present


def check_workflow_dir(desktop: str, workflow_dir: Path, validator) -> None:
    workflow_id = workflow_dir.name
    if not ID.match(workflow_id):
        fail(workflow_dir, "workflow id must be lowercase letters, digits, "
                           "'.', '_' or '-', starting with a letter or digit")
        return

    entries = sorted(p for p in workflow_dir.iterdir() if p.name != "assets")
    jsons = [p for p in entries if p.suffix == ".json"]
    others = [p for p in entries if p.suffix != ".json"]

    for stray in others:
        fail(stray, "a workflow folder holds one .json and an optional assets/ "
                    "directory, nothing else")

    if len(jsons) != 1:
        fail(workflow_dir, f"expected exactly one .json, found {len(jsons)}")
        return

    doc_path = jsons[0]
    # The folder name is the workflow's id, and it is what someone types to
    # install it. Naming the file the same thing removes the only ambiguity
    # left about what "this workflow" refers to.
    if doc_path.stem != workflow_id:
        fail(doc_path, f"must be named {workflow_id}.json to match its folder")

    try:
        raw = doc_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail(doc_path, "not valid UTF-8")
        return

    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail(doc_path, f"invalid JSON: {exc}")
        return

    schema_errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.path))
    for err in schema_errors:
        where = "/".join(str(p) for p in err.path) or "(root)"
        fail(doc_path, f"{where}: {short(err.message)}")
    if schema_errors:
        return

    if doc["desktop"] != desktop:
        fail(doc_path, f"declares desktop '{doc['desktop']}' but sits under "
                       f"'{desktop}/'; the folder is what the app keys on")

    # Every image must exist, and every image present should be used — an
    # unreferenced file is weight in everyone's clone for nothing.
    referenced: set[str] = set()
    workflow = doc["workflows"][0]
    if "image" in workflow:
        referenced.add(workflow["image"])
    for step in workflow["steps"]:
        if "image" in step:
            referenced.add(step["image"])

    present = check_assets(workflow_dir)
    for missing in sorted(referenced - present):
        fail(doc_path, f"references {missing}, which is not in assets/")
    for unused in sorted(present - referenced):
        fail(workflow_dir / unused, "not referenced by the workflow")


def main() -> int:
    if not SCHEMA.exists():
        print(f"error: {SCHEMA} is missing", file=sys.stderr)
        return 2
    validator = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))

    check_top_level()

    if not WORKFLOWS.exists():
        print("error: workflows/ is missing", file=sys.stderr)
        return 2

    counted = 0
    for desktop_dir in sorted(WORKFLOWS.iterdir()):
        if not desktop_dir.is_dir():
            fail(desktop_dir, "workflows/ holds one directory per desktop id")
            continue
        if not ID.match(desktop_dir.name):
            fail(desktop_dir, "desktop id must be lowercase letters, digits, "
                              "'.', '_' or '-'")
            continue
        for entry in sorted(desktop_dir.iterdir()):
            if not entry.is_dir():
                fail(entry, "a desktop folder holds one directory per workflow; "
                            "a bare .json here is the old flat layout")
                continue
            check_workflow_dir(desktop_dir.name, entry, validator)
            counted += 1

    if problems:
        print(f"{len(problems)} problem(s):\n", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    print(f"{counted} workflow(s) checked, all well-formed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
