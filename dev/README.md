# Development

## Layout

Only `plugins/anki-agent/` ships. Everything else is for development.

| Path | What | Ships |
| --- | --- | --- |
| `.claude-plugin/marketplace.json` | Marketplace entry; `source` points to `./plugins/anki-agent` | no (read at install) |
| `plugins/anki-agent/` | The plugin: `.claude-plugin/plugin.json` and `skills/anki-agent/` | **yes** |
| `dev/anki-connect/` | AnkiConnect fork (git submodule), the API reference | no |
| `dev/tests/` | Unit tests, smoke test, test-profile seeding, example prompts | no |
| `dev/check_api.py` | API conformance check | no |
| `dev/assets/` | Social preview image for the GitHub repo (PNG plus its HTML source) | no |
| `dev/release.py` | Publishes the GitHub release for the current plugin version | no |
| `ruff.toml` | Formatter and linter config | no |
| `CLAUDE.md` | Instructions for coding agents working on this repo | no |
| `skills-lock.json` | Agent skills used while developing (skill-creator, grill-me-better, …) | no |

The Claude Code plugin copies `plugins/anki-agent/`. The skills CLI and `gh skill` copy only `plugins/anki-agent/skills/anki-agent/`.

## Setup

```bash
git clone --recurse-submodules https://github.com/kleinlennart/anki-agent
npx skills install    # restores the dev skills from skills-lock.json into .claude/ (gitignored)
```

## Checks

- **Format and lint:** `uvx ruff@0.15 format && uvx ruff@0.15 check` from the repo root. The config is in [`ruff.toml`](../ruff.toml) at the root, which covers `plugins/` and `dev/` and skips the submodule. The target is Python 3.8, because that's what the skill promises users. `ruff check --fix` applies the safe fixes.
- **API conformance:** `python3 -I dev/check_api.py`. It checks every v1 method and literal param in the plugin and the tests against `dev/anki-connect/api-v1.schema.json`. If Anki is running, it also reports drift between the installed add-on and the pinned schema. Run it after changing the skill and after bumping the submodule.
- **Unit tests:** `python3 -I -m unittest discover -s dev/tests` runs the offline tests in [tests/test_anki.py](tests/test_anki.py) in under a second, with no Anki needed. They replace the API with a fake and cover the text helpers, input loading, transport errors and exit codes, operation waiting, `batch` chunking and `preflight` matching.
- **Smoke test:** create an Anki profile named `agent-test`, switch to it, then run `python3 -I dev/tests/smoke.py`. It refuses to run on any other profile.
- **Behaviour checks:** seed the test profile with `python3 -I dev/tests/seed.py`, then run the prompts in [tests/prompts.md](tests/prompts.md).

## Updating the AnkiConnect reference

```bash
cd dev/anki-connect
git fetch upstream && git merge --ff-only upstream/master && git push origin master
cd ../.. && python3 -I dev/check_api.py
```

Then commit the new submodule pointer.

## Release

Keep the plugin version, the git tag and the GitHub release in sync: Claude Code caches installs by the plugin version, and `gh skill install` and `update` resolve to the latest release.

1. Bump `version` in `plugins/anki-agent/.claude-plugin/plugin.json` (semver), then commit and push.
2. `python3 -I dev/release.py` checks that everything is committed and pushed and that the tag is new, then runs `gh skill publish --tag v<version>`. That validates the skill and creates the release with generated notes. Add `--dry-run` to validate only.

## Ideas

- **Media.** Pronunciation audio and images for language cards. Files you supply already work through `media.store`.
- **Automated evals.** Turn `dev/tests/prompts.md` into `claude plugin eval` cases.
- **Upstream.** PR the skill to AnkiConnect?
