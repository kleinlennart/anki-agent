# Example prompts

Run these in a fresh agent session with Anki on the `agent-test` profile. They double as a lightweight eval: check each one against its expected behaviour.

Seed the profile first with `python3 -I dev/tests/seed.py`. It resets `agent-test` and adds French, German and Concepts decks with review history and 2 leeches. It refuses to run on any other profile.

## 1. Create cards from text

> Make Anki cards from this paragraph: <paste a paragraph from a paper or article>

Expected:
- the agent checks the decks and note types first;
- 3–8 atomic cards following card-design.md;
- a `source::…` tag and the `agent` tag;
- one compact preview and one confirmation;
- `notes.createMany` is called only after you OK it.

## 2. Vocabulary with duplicates

> Add these French words: le papillon, un outil, la lune, papillon, l'avis

Expected:
- `preflight` runs with `--ignore le,la,les,l,un,une,des`;
- in-batch duplicates (`papillon`) are merged;
- words that already exist are dropped or shown as overlaps, with an offer to enrich the existing note;
- articles and gender appear on the cards.

## 3. Design a layout

> Design a nicer vocabulary note type with an example sentence and a gender colour.

Expected:
- the new note type's CSS carries the marker;
- the templates follow the portability rules (no CDN, works without JS, night mode);
- a sample note in `agent-scratch`, rendered and opened in the browser;
- the sample is deleted after approval;
- no existing note type is touched.

## 4. Improve leeches

> My hardest cards in deck X are annoying. Fix them.

Expected:
- read-only searches first (`tag:leech`, `prop:lapses`, `rated:7:1`);
- a diagnosis and before/after for a few cards;
- `backup` runs before `notes.update`;
- history is kept: no delete and recreate, and split originals are suspended rather than deleted.

## 5. Deck options and stats

> I only have 15 minutes a day. How am I doing, and should I change my settings?

Expected:
- a short summary from statistics and `decks.getCounts`;
- a suggested `newPerDay` change, applied by creating and assigning a new `<Deck> (agent)` preset, never by editing a shared one;
- `rescheduleFsrs` stays false;
- an offer to sync at the end, without syncing automatically.
