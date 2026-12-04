#!/usr/bin/env python3
"""Reset the agent-test profile and seed it with realistic eval data.

Refuses to run on any profile other than agent-test.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins" / "anki-agent" / "skills" / "anki-agent" / "scripts" / "anki.py"
STOCK = {
    "Basic",
    "Basic (and reversed card)",
    "Basic (optional reversed card)",
    "Basic (type in the answer)",
    "Cloze",
    "Image Occlusion",
}


def call(method, params=None, ok=True):
    p = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "call", method, json.dumps(params or {})], capture_output=True, text=True
    )
    if p.returncode and ok:
        sys.exit(f"{method} failed: {p.stderr}")
    return json.loads(p.stdout) if p.stdout.strip() else None


def reset():
    for deck in call("decks.list"):
        if deck["name"] != "Default" and "::" not in deck["name"]:
            call("decks.delete", {"decks": [{"id": deck["id"]}], "deleteCards": True})
    leftover = call("notes.search", {"query": "", "limit": 1000})["ids"]
    if leftover:
        call("notes.delete", {"ids": leftover})
    custom = [{"id": t["id"]} for t in call("noteTypes.list") if t["name"] not in STOCK]
    if custom:
        call("noteTypes.deleteUnused", {"noteTypes": custom})
    for preset in call("deckPresets.list"):
        if preset["id"] != "1":
            call("deckPresets.delete", {"preset": {"id": preset["id"]}}, ok=False)


def note(note_type, deck, front, back, tags=()):
    return {
        "noteType": {"name": note_type},
        "deck": {"name": deck},
        "fields": {"Front": front, "Back": back},
        "tags": list(tags),
    }


SEED = [
    # French: recognition cards with reverse, plus English-front production cards.
    note("Basic (and reversed card)", "Français", "le chat", "the cat"),
    note("Basic (and reversed card)", "Français", "le chien", "the dog"),
    note("Basic (and reversed card)", "Français", "la fenêtre", "the window"),
    note("Basic (and reversed card)", "Français", "avoir raison", "to be right"),
    note("Basic (and reversed card)", "Français", "l'outil (m.)", "the tool"),
    note("Basic (and reversed card)", "Français", "la voiture", "the car"),
    note("Basic", "Français", "house", "la maison (f.)"),
    note("Basic", "Français", "to run", "courir"),
    note("Basic", "Français", "the opinion", "l'avis (m.)"),
    note(
        "Basic",
        "Français",
        "French months",
        "janvier, février, mars, avril, mai, juin, juillet, août, septembre, octobre, novembre, décembre",
        ["grammar"],
    ),
    note(
        "Basic",
        "Français",
        "être (présent)",
        "je suis, tu es, il/elle est, nous sommes, vous êtes, ils/elles sont",
        ["grammar"],
    ),
    # German
    note("Basic", "Deutsch", "der Hund", "the dog"),
    note("Basic", "Deutsch", "die Katze", "the cat"),
    note("Basic", "Deutsch", "das Fenster", "the window"),
    note("Basic", "Deutsch", "laufen – lief – gelaufen", "to run"),
    note("Basic", "Deutsch", "die Meinung", "the opinion"),
    # Concepts
    note("Basic", "Concepts", "What is spaced repetition?", "Reviewing material at increasing intervals."),
    note("Basic", "Concepts", "What is the forgetting curve?", "The decline of memory retention over time."),
]


def review(card_id, ratings):
    for rating in ratings:
        for _ in range(5):
            token = call("scheduling.predict", {"cardId": card_id})["stateToken"]
            params = {"cardId": card_id, "rating": rating, "stateToken": token}
            if call("scheduling.answer", params, ok=False) is not None:
                break
            time.sleep(1.1)
        else:
            sys.exit(f"could not answer card {card_id}")


def main():
    if call("collection.get")["profile"] != "agent-test":
        sys.exit("Switch Anki to the agent-test profile first.")
    reset()
    for deck in ("Français", "Deutsch", "Concepts"):
        call("decks.create", {"name": deck})
    created = call("notes.createMany", {"notes": SEED})["items"]
    note_ids = [item["result"]["noteId"] for item in created]
    # Give most notes review history; make the two overloaded French cards leeches.
    leeches = {"French months", "être (présent)"}
    for nid, spec in zip(note_ids, SEED):
        cards = call("notes.get", {"id": nid})["cardIds"]
        if spec["fields"]["Front"] in leeches:
            review(cards[0], ["easy"] + ["again", "good"] * 8)
        elif spec["deck"]["name"] != "Concepts":
            for card in cards:
                review(card, ["easy", "good"])
    print(
        json.dumps(
            {
                "notes": len(note_ids),
                "leeches": len(call("cards.search", {"query": "tag:leech"})["ids"]),
                "reviewed": len(call("cards.search", {"query": "-is:new", "limit": 1000})["ids"]),
            }
        )
    )


if __name__ == "__main__":
    main()
