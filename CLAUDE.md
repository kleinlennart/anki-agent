# anki-agent

An agent skill and Claude Code plugin that works with Anki through the AnkiConnect add-on's API v1. It is an independent project, not part of AnkiConnect: don't use AnkiConnect's or Anki's name or branding as if they were ours.

## Product vs. development

- **Only `plugins/anki-agent/` ships.** It holds `.claude-plugin/plugin.json` and `skills/anki-agent/` (`SKILL.md`, `references/`, `scripts/anki.py`). Everything else is dev-only: `dev/`, the root `README.md`, `ruff.toml`, `skills-lock.json`, and this file.
- The skill folder name must equal `name` in `SKILL.md` (Agent Skills spec).
- `dev/anki-connect/` is a submodule: our fork of FooSoft/anki-connect, with an `upstream` remote. Use `API_V1.md` and `api-v1.schema.json` there as the API reference. Don't edit it; see `dev/README.md` for how to update it.

## Code rules

- `anki.py` runs on users' machines as `python3 -I anki.py`: standard library only, Python 3.8 compatible.
- `anki.py` exit codes are part of the skill's contract (documented in its docstring and in `SKILL.md` → Errors). Change both together.
- Keep these values stable. Users' collections depend on them:
  - the note type CSS marker `/* created-by: anki-agent */`
  - the preset name suffix ` (agent)`
  - the note tag `agent`
  - the config folder `~/.config/anki-agent/`
- In the skill docs, write API examples as `` `call <method> '<json>'` ``, so `dev/check_api.py` can validate them.

## Checks

Run these before committing:

```bash
uvx ruff@0.15 format && uvx ruff@0.15 check
python3 -I -m unittest discover -s dev/tests   # offline, no Anki needed
python3 -I dev/check_api.py                    # API usage vs. pinned schema; drift vs. running Anki
```

Live tests need Anki running with the **`agent-test`** profile open: `python3 -I dev/tests/smoke.py`, and `dev/tests/seed.py` to reset that profile. Never write to any other Anki profile: they hold the user's real collection and review history. On another profile, use read-only commands only (`help`, `count`, `find`, `notetype`, `preflight`), and only when needed.

## Releasing

1. Changes in `plugins/` reach users only with a version bump: Claude Code caches installs by `version` in `plugins/anki-agent/.claude-plugin/plugin.json`. Use semver.
2. Commit and push, then run `python3 -I dev/release.py`. It creates the GitHub release `v<version>`, which `gh skill install` and `update` use.
3. `v*` tags are protected and releases are immutable. A tag can't be moved or reused: to fix a release, bump the version and release again.
