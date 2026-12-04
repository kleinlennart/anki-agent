# Improving existing cards

Existing cards carry review history, so changes are tier 3 unless the user asked for that specific edit. Editing a note's fields keeps its scheduling. Deleting and recreating a note throws away its whole review history, so always edit in place.

## Finding weak cards

- **The card on screen** ("this card", "the current card"): `current`. It reads the reviewer, or the notes selected in the browser, and shows lapses, reps and difficulty or ease per card.
- **Leeches:** `find 'tag:leech'`, or by lapses: `count cards -- 'prop:lapses>=4'`, then `find 'prop:lapses>=4' --limit 30 --stats`.
- **Hard cards:** `find 'prop:d>0.8' --stats` (FSRS difficulty) or `find 'prop:ease<2' --stats` (SM-2).
- **Overloaded cards:** long answers, long lists, or several unrelated facts on one card. Use `find '<deck query>'` and judge the field length.
- **Recently failed:** `find 'rated:7:1' --stats` (answered Again in the last 7 days).

Use the scheduler from `call collection.get`: `fsrs` or `sm2`. `--stats` shows difficulty for FSRS cards and ease for SM-2 cards; rank by lapses, then by difficulty or ease.

## What to do with a weak card

Diagnose it against [card-design.md](card-design.md), then propose one of these:

- **Rewrite:** clearer prompt, shorter answer, added context cue. This uses `notes.update` and keeps the history.
- **Split:** create new focused notes (tier 2), then suspend the original instead of deleting it: `cards.setSuspended`. Mention that the user can delete it later.
- **Add a hook:** an example, a mnemonic or a connection in an Extra field.
- **Retire:** suggest suspending cards that aren't worth learning. Never delete without asking.

## Applying

1. Show a short before/after for up to about 10 cards. For more, show a sample and the total.
2. `backup '<deck>'`, then `notes.update` per note. For many notes, use `batch` with `notes.update` commands.
3. Tag the changed notes with `agent` too (`tags.add`), so they can be found later.
4. Leech tags: remove `leech` (`tags.remove`) only from cards you actually rewrote.
