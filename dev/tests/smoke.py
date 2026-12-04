#!/usr/bin/env python3
"""End-to-end smoke test for scripts/anki.py against a throwaway Anki profile.

Refuses to run unless the active profile is named ANKI_TEST_PROFILE (default: agent-test).
Creates and then removes a deck `agent-smoke` and a note type `agent-smoke-type`.

Run from anywhere: python3 -I dev/tests/smoke.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins" / "anki-agent" / "skills" / "anki-agent" / "scripts" / "anki.py"
PROFILE = os.environ.get("ANKI_TEST_PROFILE", "agent-test")
MARKER = "/* created-by: anki-agent */"
DECK, TYPE = "agent-smoke", "agent-smoke-type"


def run(*args, ok=True):
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)
    if ok and proc.returncode != 0:
        sys.exit(f"FAILED: anki.py {' '.join(args)}\n{proc.stderr}")
    return proc


def call(method, params=None):
    out = run("call", method, json.dumps(params or {})).stdout.strip()
    return json.loads(out) if out else None


def check(label, condition):
    print(("ok   " if condition else "FAIL ") + label)
    if not condition:
        sys.exit(1)


def main():
    profile = call("collection.get")["profile"]
    if profile != PROFILE:
        sys.exit(f"Active profile is '{profile}'. Switch Anki to '{PROFILE}' first; never run this on real data.")

    cleanup()
    try:
        body()
    finally:
        cleanup()
        print("cleanup done")


def cleanup():
    """Remove leftovers from earlier runs; ignores what isn't there."""
    run("call", "decks.delete", json.dumps({"decks": [{"name": DECK}], "deleteCards": True}), ok=False)
    run("call", "noteTypes.deleteUnused", json.dumps({"noteTypes": [{"name": TYPE}]}), ok=False)


def body():
    check("help lists namespaces", "notes:" in run("help").stdout)
    check("help shows a method signature", "params: {notes: NoteInput[]" in run("help", "notes.createMany").stdout)

    call("decks.create", {"name": DECK})
    call(
        "noteTypes.create",
        {
            "name": TYPE,
            "fields": [{"name": "Front"}, {"name": "Back"}],
            "templates": [
                {"name": "Card 1", "questionHtml": "{{Front}}", "answerHtml": "{{FrontSide}}<hr id=answer>{{Back}}"}
            ],
            "css": MARKER + "\n.card { font-family: system-ui; }",
        },
    )
    info = json.loads(run("notetype", TYPE).stdout)
    check("own note type is agentOwned and safeToEdit", info["agentOwned"] and info["safeToEdit"])
    basic = json.loads(run("notetype", "Basic").stdout)
    check("built-in Basic is not agentOwned", not basic["agentOwned"])

    def note(front, back):
        return {
            "noteType": {"name": TYPE},
            "deck": {"name": DECK},
            "fields": {"Front": front, "Back": back},
            "tags": ["agent"],
        }

    created = call("notes.createMany", {"notes": [note("the butterfly", "le papillon"), note("a tool", "un outil")]})
    note_ids = [item["result"]["noteId"] for item in created["items"]]
    check("createMany created 2 notes", len(note_ids) == 2)

    with tempfile.TemporaryDirectory() as tmp:
        candidates = Path(tmp) / "notes.json"
        candidates.write_text(
            json.dumps(
                {
                    "notes": [
                        note("the butterfly", "le papillon"),  # exact duplicate
                        note("butterfly", "un papillon"),  # same after ignoring articles
                        note("a tool / the tools", "x"),  # contains
                        note("the moon", "la lune"),  # new
                    ]
                }
            ),
            encoding="utf-8",
        )
        rows = [
            json.loads(line)
            for line in run(
                "preflight", str(candidates), "--query", f"deck:{DECK}", "--ignore", "the,a,le,la,un"
            ).stdout.splitlines()
        ]
        by_index = {r["i"]: r for r in rows}
        check("preflight: native exact duplicate", "exactDuplicateOf" in by_index.get(0, {}))
        check(
            "preflight: normalized duplicate", any(m["kind"] == "same" for m in by_index.get(1, {}).get("matches", []))
        )
        check("preflight: contains match", any(m["kind"] == "contains" for m in by_index.get(2, {}).get("matches", [])))
        check("preflight: new card not flagged", 3 not in by_index)

        commands = Path(tmp) / "batch.json"
        commands.write_text(
            json.dumps(
                [
                    {"method": "tags.add", "params": {"noteIds": note_ids, "tags": ["smoke"]}},
                    {"method": "decks.list", "params": {}},
                ]
            ),
            encoding="utf-8",
        )
        check("batch runs in order", run("batch", str(commands)).returncode == 0)

    check("count finds tagged notes", run("count", "notes", f"deck:{DECK} tag:smoke").stdout.strip() == "2")
    check("find prints rows", len(run("find", f"deck:{DECK}").stdout.splitlines()) == 2)

    backup = json.loads(run("backup", DECK).stdout)
    check("backup wrote an .apkg", Path(backup["backup"]).is_file())
    Path(backup["backup"]).unlink()


if __name__ == "__main__":
    main()
