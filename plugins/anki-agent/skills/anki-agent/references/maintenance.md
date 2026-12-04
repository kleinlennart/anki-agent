# Collection maintenance

Everything that changes existing items is tier 3: counts, backup, explicit OK, then batches. Reads are free, so measure before you propose anything.

## Duplicates already in the collection

- Write the terms of a deck to a JSON list of strings (from `find`), then run `preflight terms.json --no-validate --query '<deck>'` to find same-word groups.
- For each group, propose which note to keep: the one with the most reviews or the best content. Merge useful fields into it with `notes.update`, then suspend the others. Delete only with explicit OK.

## Tags

- `call tags.list` gives the whole tag list. Look for near-identical tags (case, plural, typos) and flat tags that could be hierarchical (`bio-cell` → `bio::cell`).
- Rename with `tags.replace` (`{"from":"bio-cell","to":"bio::cell","allNotes":true}`, or `noteIds` instead of `allNotes` to limit it). Remove unused tags with `tags.deleteUnused`.

## Empty and broken notes

- `call notes.findEmpty '{"criterion":"allFieldsEmpty"}'`, or `noCards` / `allQuestionsEmpty` as the criterion. Show the list before deleting anything.
- `call collection.checkIntegrity` is the Check Database equivalent. Only run it with consent, since it can modify the collection.

## Decks

- `decks` (or `decks '<deck>' --depth 1`), plus `call decks.getCounts '{"deck":{"name":"X"}}'` for one deck's workload.
- Moving cards (`cards.move`) keeps their scheduling. Deleting a deck deletes its cards, so propose moving them first.

## Deck options (presets)

A preset is shared by every deck that uses it. `decks.list` shows each deck's `presetId`, so count how many decks share a preset before touching it.

1. **Read:** `call deckPresets.get '{"preset":{"id":"<presetId>"}}'`. `help deckPresets.update` lists the setting names.
2. **Change one deck:** create a new preset (`deckPresets.create`, cloning the current one) named `<Deck> (agent)`, apply the changed settings (`deckPresets.update`), then assign it only to the target deck (`deckPresets.assign`).
3. **Editing an existing preset in place** is allowed only if its name ends with ` (agent)` and exactly one deck uses it.
4. **Keep `rescheduleFsrs: false`** unless the user explicitly wants all cards rescheduled. Full rescheduling changes due dates across the deck.
5. **Preview:** show the settings that change (for example `newPerDay 20 → 10`), the deck and the affected card count. Explain the effect in one line ("halves new cards per day, reviews unaffected").

Sensible starting points to suggest, never to impose:
- `newPerDay` should fit the daily review time in preferences. Roughly 10 new cards per day adds about 100 reviews per day after a few weeks.
- If FSRS is in use, desired retention is usually 0.85–0.90.
- Lower `leechThreshold` (e.g. 6) for language decks where leeches should be rewritten early.
