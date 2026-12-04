#!/usr/bin/env python3
"""Publish a GitHub release whose tag matches the plugin version.

Reads `version` from plugins/anki-agent/.claude-plugin/plugin.json, checks that the
working tree is clean, pushed, and not yet released under that tag, then runs
`gh skill publish --tag v<version>` (which validates the skill and creates the release).

Bump the version in plugin.json and commit and push first.
Run from anywhere: python3 -I dev/release.py [--dry-run]
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "plugins" / "anki-agent" / ".claude-plugin" / "plugin.json"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main():
    dry_run = "--dry-run" in sys.argv[1:]
    tag = "v" + json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]

    problems = []
    if git("status", "--porcelain"):
        problems.append("working tree has uncommitted changes")
    git("fetch", "--quiet", "origin")
    if git("rev-parse", "HEAD") != git("rev-parse", "@{upstream}"):
        problems.append("HEAD is not the same as its upstream branch; push or pull first")
    if git("ls-remote", "--tags", "origin", f"refs/tags/{tag}"):
        problems.append(f"{tag} is already released; bump version in {MANIFEST.relative_to(ROOT)}")
    if problems:
        sys.exit("cannot release:\n- " + "\n- ".join(problems))

    command = ["gh", "skill", "publish", "--tag", tag] + (["--dry-run"] if dry_run else [])
    print(("validating " if dry_run else "publishing ") + tag)
    sys.exit(subprocess.run(command, cwd=ROOT).returncode)


if __name__ == "__main__":
    main()
