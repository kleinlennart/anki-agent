# Creating cards

## Workflow

1. **Scope.** Settle the deck, the note type and roughly how many cards, from preferences or a quick question. Read the source material, and pick what's worth remembering rather than everything.
2. **Draft** the notes following [card-design.md](card-design.md). Write them as `notes.createMany` params to a temp file:
   ```json
   {"notes": [{"noteType": {"name": "Basic"}, "deck": {"name": "Biology"},
               "fields": {"Front": "…", "Back": "…"}, "tags": ["agent", "source::campbell-ch3"]}]}
   ```
   Field names must match the note type exactly (`notetype '<name>'`). Every note gets the `agent` tag. If the deck doesn't exist yet, include `decks.create` in the preview.
3. **Preflight:** `preflight notes.json --ignore <articles/particles of the language>`.
   - `exactDuplicateOf` or `issues` with `duplicate`: Anki's own exact match. Drop the note without asking.
   - `same`: equal after normalizing (case, accents, HTML, ignored words). Usually a duplicate. Drop it unless it's clearly another sense.
   - `contains` / `similar`: possible overlap. Show these in the preview next to the existing card. Where it helps, suggest adding the new example or context to the existing note (`notes.update`, which counts as tier 3 only if that note has reviews) instead of creating a new one.
   - `sameAsInBatch`: duplicates inside your own draft. Merge them.
   - Other issues (`missingCloze`, `emptyFirstField`, `unknownField`): fix them yourself.
4. **Preview.** Show one compact line per card (`Front → Back`), the flagged near-duplicates, and the totals: "24 new cards in Biology, 3 dropped as duplicates, 2 overlaps to decide". Ask once.

   If the user already said to go ahead, skip the question and create the cards. Still drop clear duplicates, and report the overlaps afterwards so the user can decide on them later.
5. **Write:** `call notes.createMany @notes.json`. Report the counts and any item errors.
6. **Show it** if the user wants: `call browser.open '{"query":"tag:agent added:1"}'`.

## Source-specific tips

- **Papers and books.** Cover the core claims, definitions, key numbers the user cares about, and why it matters. Skip author lists and methods details unless asked. Add a source tag.
- **Code and docs.** Card the APIs and concepts the user actually uses. Prefer "What does `x` do / when do you use it?" over syntax trivia.
- **Chats and notes.** The user's own words are valuable. Keep their phrasing in prompts where possible.
- **Word lists.** Normalize them first (lemma, article, gender, irregular forms). Check the whole list with `preflight` before drafting example sentences, so no effort goes into duplicates.

## Large batches

- **More than 100 cards:** preview a sample of about 10 plus the totals, then create them in chunks of 100. Check the item errors after each chunk.
- **Long runs:** `notes.createMany` with `"atomic": true` adds the whole chunk or nothing.
