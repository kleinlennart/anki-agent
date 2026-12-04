---
name: anki-agent
description: Create, improve and organize Anki flashcards through the AnkiConnect add-on - turn notes, papers, code or vocabulary into well-designed cards without duplicates, design new note types and card layouts (HTML/CSS/JS), tune deck options, clean up tags and leeches, and read study statistics. Use whenever the user mentions Anki, flashcards, spaced repetition, decks or cards to study.
license: MIT
---

# Anki via AnkiConnect

Anki Desktop must be running with the AnkiConnect add-on (code `2055492159`). All access goes through one script.
Run it as `python3 -I scripts/anki.py <command>`, with the path relative to this skill's folder.

| Command | Use |
| --- | --- |
| `help [namespace\|method]` | Live API docs from the installed add-on. Check a method here before its first use. |
| `call <method> '<json>'` | One call. Params can be inline JSON, `@file.json` or `-` (stdin). Operations are awaited. `--brief` strips HTML. |
| `batch <file>` | Ordered `[{method, params}, …]` run through `api.execute`. One line per result. |
| `find '<query>' [--fields A,B] [--stats]` | Notes as compact plain-text rows. Use this to read, not `notes.getMany`. `--stats` adds each card's deck, reps, lapses and difficulty (0-1, as in `prop:d`) or ease. |
| `decks ['<deck>'] [--depth N]` | Deck names as an indented tree; `(+n)` counts subdecks below `--depth`. Use this, not `decks.list`. |
| `current [--limit 20]` | The note on screen with its cards' stats: the reviewer's card, else the notes selected in the browser. |
| `count notes\|cards -- '<query>'` | Counts only. Use `--` when the query starts with `-`. |
| `preflight <notes.json> --ignore der,die,das` | Native validation plus near-duplicate search across all fields. |
| `notetype '<name>' [--full]` | Fields, templates, usage, `agentOwned`, `safeToEdit`. |
| `backup '<deck>' …` | `.apkg` export with scheduling to `~/.config/anki-agent/backups/`. |

Searches use Anki syntax (`deck:"Spanish::Verbs" tag:leech -is:new`). IDs are strings. Write files such as `notes.json` to a temporary folder, not the user's project.

## Before anything else

1. **Preferences.** Read `~/.config/anki-agent/preferences.md` if it exists. If it doesn't, do the task with the defaults, then offer the 2-minute interview in [references/interview.md](references/interview.md) in one line at the end. Don't let the offer hold up what the user asked for. Preferences shape style and amount, but not the safety rules below.
2. **Look before writing.** Check what exists: `decks --depth 1` (then `decks '<deck>'` for the branch you'll write to), `call noteTypes.list`, then `notetype` for the type you plan to use. People's collections have their own decks, note types and field names, and cards that fit those are worth more than cards in a new structure.

## Risk tiers

A collection often holds years of review history. Losing it is far worse than an extra question, but constant questions make the skill tiring to use. So match caution to what's at stake: keep previews short, ask once per batch, and don't ask twice for the same thing.

1. **Read** (search, stats, inspecting, rendering): just do it.
2. **Create** new notes, decks, note types or presets: compact preview, then one OK for the whole batch. If the user already said to go ahead ("just add them"), skip the question: run `preflight`, create, and report what was added and skipped. Tag every created note `agent` so the user can always find and undo the agent's work with `tag:agent`.
3. **Change what exists** (edit, delete, move, retag, reschedule notes with review history, structural note-type edits, presets other decks use, anything bulk):
   1. show counts and a short before/after;
   2. run `backup` for the affected decks;
   3. get an explicit OK for that specific change;
   4. apply it in batches of at most 100;
   5. report what changed.

   A small edit the user explicitly asked for, such as fixing one card, is fine without backup or extra confirmation.

Existing note types, templates and presets the agent didn't create belong to the user's setup. Shared decks and other add-ons often depend on them, so change them only when the user explicitly asks after seeing the impact.

Syncing pushes changes to every device, so leave `collection.sync` to the user. After a session that wrote anything, offer it in one line.

`collection.undo` reverts only the last step, which is why tier 3 backs up first.

## Jobs

Read the guide for the current job before starting:

- **Create cards** from text, files, chats, code or word lists → [references/creating.md](references/creating.md) and [references/card-design.md](references/card-design.md)
- **Design note types and layouts** → [references/templates.md](references/templates.md)
- **Improve existing cards** (unclear, overloaded, leeches) → [references/improving.md](references/improving.md)
- **Maintenance** (duplicates, tags, empty cards, decks, deck options) → [references/maintenance.md](references/maintenance.md)
- **Study insights** (what's weak, workload, progress) → [references/insights.md](references/insights.md)

## Ownership markers

- **Note types the agent creates** contain `/* created-by: anki-agent */` in their CSS. `notetype` reports these as `agentOwned`. Only agent-owned types without reviewed cards (`safeToEdit: true`) may be edited freely. Everything else counts as tier 3.
- **Presets the agent creates** have names ending in ` (agent)`.

## Errors

- `error <code> <type>: …` on stderr with exit 1 means the API rejected the call. Check `help <method>` and fix the params. If a write's response was lost, search for the result before retrying, because the write may already have been committed.
- `current` exits 1 with "no card in the reviewer or browser": ask the user to open the card in a review or select it in the browser.
- `editorConflict`: ask the user to close the Anki editor.
- `collectionUnavailable`: no profile is open.
- Exit 2: wrong command line or unreadable input file. Exit 3: an operation was still running at the timeout; the message has its handle.
- Exit 4 means AnkiConnect is unreachable: ask the user to start Anki. Exit 5: AnkiConnect refused the request (API key or origin); the message says which.
