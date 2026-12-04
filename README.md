# anki-agent

An [Agent Skill](https://agentskills.io) that lets coding agents work with your Anki collection through the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on. It works with Claude Code, Codex, Cursor, Gemini CLI and any other agent that loads `SKILL.md` skills.

- **Create cards** from notes, papers, code, chats or word lists. Cards follow spaced-repetition best practice, and duplicates are caught across the whole collection. Article differences, accents and reverse-direction cards are all detected, which matters most for language learning.
- **Design note types and layouts.** Anki renders cards as web pages, so the agent can build new HTML/CSS/JS layouts that work on desktop and mobile.
- **Improve and maintain**: rewrite leeches (cards you keep failing), split overloaded cards, clean up tags and duplicates, tune deck options.
- **Study insights**: workload, weak topics and gaps, summarized.

> **Independent project.** anki-agent is not affiliated with or endorsed by AnkiConnect or Anki. It only talks to AnkiConnect's API. For problems with the add-on itself, see [AnkiConnect's issue tracker](https://github.com/FooSoft/anki-connect/issues).

## Safety

The skill is careful with your review history:

| What the agent does                                                      | When                                                                            |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| Reads freely                                                             | Searches, stats, inspecting cards                                               |
| Shows a short preview and asks once                                      | Creating notes, decks, note types or presets                                    |
| Shows counts and before/after, exports a `.apkg` backup, asks explicitly | Changing anything with review history, structural note-type edits, bulk changes |

It never alters note types or deck presets it didn't create unless you explicitly ask. It never syncs on its own. Every note it creates or edits is tagged `agent`.

## Requirements

- **Anki Desktop**, running, with **AnkiConnect** installed: Tools → Add-ons → Get Add-ons → code `2055492159`. The skill uses AnkiConnect's API v1, the JSON-RPC endpoint at `/api/v1`.
- **`python3`** (3.8 or later). The script uses only the standard library.

## Install

**Claude Code** (as a plugin, so updates arrive automatically):

```
/plugin marketplace add kleinlennart/anki-agent
/plugin install anki-agent@anki-agent
```

**Any agent**, with one of the skill installers. Each asks which agents to install for.

```bash
# skills CLI (npm)
npx skills add kleinlennart/anki-agent -g             

# GitHub CLI, preview             
gh skill install kleinlennart/anki-agent anki-agent --scope user   
```

**Manually:** copy or symlink `plugins/anki-agent/skills/anki-agent/` into the folder your agent loads skills from. For Claude Code that's `~/.claude/skills/`.

```bash
git clone https://github.com/kleinlennart/anki-agent
ln -s "$PWD/anki-agent/plugins/anki-agent/skills/anki-agent" ~/.claude/skills/anki-agent
```

Then ask your agent something like "make Anki cards from this article" or "how is my French deck doing?".

## Personalize

The first time you create cards, the agent offers a 2-minute interview: goals, level, daily time, languages, format, past frustrations. It saves the answers to `~/.config/anki-agent/preferences.md`. Edit that file at any time. It is never overwritten by updates.

## Configuration

| Variable               | Default                                                 |
| ---------------------- | ------------------------------------------------------- |
| `ANKI_CONNECT_URL`     | `http://127.0.0.1:8765/api/v1`                          |
| `ANKI_CONNECT_API_KEY` | unset; set it if you configured `apiKey` in AnkiConnect |

Backups go to `~/.config/anki-agent/backups/`. Restore one with File → Import in Anki.

## The script

`plugins/anki-agent/skills/anki-agent/scripts/anki.py` is a small client you can also use yourself:

```bash
python3 -I plugins/anki-agent/skills/anki-agent/scripts/anki.py help notes.createMany   # live docs from your installed add-on
python3 -I plugins/anki-agent/skills/anki-agent/scripts/anki.py find 'deck:French' --limit 5
python3 -I plugins/anki-agent/skills/anki-agent/scripts/anki.py preflight notes.json --ignore le,la,les,un,une
```

## Credits

- [AnkiConnect](https://github.com/FooSoft/anki-connect) by Alex Yatskov and contributors (GPL-3.0). It does the real work: anki-agent is only a client for its API v1, and none of its code ships here.
- [Anki](https://apps.ankiweb.net) by Damien Elmes and contributors.
- The card-design guidance builds on Piotr Wozniak's and Andy Matuschak's writing; see [card-design.md](plugins/anki-agent/skills/anki-agent/references/card-design.md#sources).

## Development

See [dev/README.md](dev/README.md) for the layout, tests, API checks and releases.
