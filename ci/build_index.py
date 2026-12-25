#!/usr/bin/env python3
"""Generate index.json — the one file that says what this marketplace holds.

Both consumers read it and neither could work without it. `raw.githubusercontent`
serves single files and cannot list a directory, so the install script has no
way to discover a workflow's files; and the catalogue page is static, so it has
nothing to ask.

The alternative was the GitHub contents API at runtime, which is never stale but
is rate-limited to 60 requests an hour for anonymous callers — shared by
everyone behind one NAT. A catalogue that works until an office hits its limit
is worse than one that is a merge behind.

Staleness is the price, and CI pays it: after every merge to main, the `index`
job in .github/workflows/validate.yml runs this and commits the result. Nobody
submitting a workflow has to touch index.json; the site's form could not anyway,
since GitHub's prefilled page creates one file. On a pull request CI only runs
this to prove the index can be built.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / "workflows"
INDEX = ROOT / "index.json"


def build() -> dict:
    desktops: dict[str, list[dict]] = {}

    for desktop_dir in sorted(p for p in WORKFLOWS.iterdir() if p.is_dir()):
        entries = []
        for workflow_dir in sorted(p for p in desktop_dir.iterdir() if p.is_dir()):
            doc_path = workflow_dir / f"{workflow_dir.name}.json"
            if not doc_path.exists():
                continue  # validate.py is what complains about this
            doc = json.loads(doc_path.read_text(encoding="utf-8"))
            workflow = doc["workflows"][0]

            assets = sorted(
                f"assets/{p.name}"
                for p in (workflow_dir / "assets").iterdir()
                if p.is_file()
            ) if (workflow_dir / "assets").is_dir() else []

            entries.append({
                "id": workflow_dir.name,
                "name": workflow["name"],
                "description": workflow["description"],
                # The shortcuts themselves, so the catalogue can show what a
                # workflow teaches without fetching every JSON to find out.
                "keys": [step["key_id"] for step in workflow["steps"]],
                "steps": len(workflow["steps"]),
                # Everything the install script must fetch, relative to the
                # workflow's folder. It cannot list a directory, so this is how
                # it knows.
                "files": [doc_path.name] + assets,
            })
        if entries:
            desktops[desktop_dir.name] = entries

    return {
        "version": 1,
        "repository": "DeepanshuPratik/onboarding-marketplace",
        "desktops": desktops,
    }


def main() -> int:
    index = build()
    rendered = json.dumps(index, indent=2, ensure_ascii=False) + "\n"

    INDEX.write_text(rendered, encoding="utf-8")
    total = sum(len(v) for v in index["desktops"].values())
    print(f"wrote index.json: {total} workflow(s) across {len(index['desktops'])} desktop(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
