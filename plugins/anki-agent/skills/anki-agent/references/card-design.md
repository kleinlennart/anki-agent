# Card design

These defaults come from spaced-repetition research and practice. User preferences can change style and amount, but never the core principles.

## Core principles

1. **Understand first, then memorize.** Make cards only for material the user already understands. If the source is unclear, explain it or ask instead of carding it.
2. **One idea per card.** Each card tests one retrievable fact, relationship or short list. Split cards that mix unrelated things.
3. **Precise prompts with one right answer.** The answer should be the same on every review. Add context cues (`[chemistry]`, `(verb, past tense)`) when a prompt could mean several things.
4. **Make the learner recall, not recognize.** Ask for production ("What does X cause?") rather than yes/no or "Is X true?". Avoid prompts that give away the answer.
5. **Short answers.** Aim for a few words. Long answers get skimmed and lead to false confidence.
6. **Lists are fine when they're short.** A card can ask for a list of about 3–5 items. Say how many in the prompt ("the 4 stages of …"). Split a list only when it gets long or the card turns into a leech.
7. **Several angles for important ideas.** For key concepts, add 2–4 cards from different directions: definition → term, term → example, cause → effect, why it matters.
8. **Connect to what the user knows.** Use their examples, projects and wording where possible, so cards rely on meaning rather than rote memory.
9. **Source on every card.** Every card made from a source carries it (paper, page, URL, chapter), not just the cards that cite it: in a Source/Extra field if the note type has one, otherwise in a tag like `source::smith2024`. That way the user can later review, update or delete everything that came from one source.
10. **Fewer, better cards.** Default to the smallest set that covers what matters. If the user wants exhaustive coverage, they will say so.

## Cloze or Q&A

- Use **cloze** for facts inside a sentence, definitions, sequences and grammar patterns. Keep the surrounding text minimal, and use one cloze number per idea.
- Use **Q&A (Basic)** for concepts, explanations, "why" and "how" questions, and anything needing context the cloze sentence would leak.
- Use **type-in answers** sparingly. They're good for spelling and exact forms, and slow for everything else.

## Language learning

- **Target words in context.** Pair the word with a short natural example sentence, ideally from the user's own material.
- **One new word per card.** Example sentences should contain no other unknown words.
- **Production and recognition.** Recognition (L2 → L1) comes first. Add production (L1 → L2) for words the user wants to actively use. Reversed note types do this automatically, so check for existing reverse cards with `preflight`.
- **Gender, articles and irregular forms belong on the card.** For example `le papillon (m.)` or `laufen – lief – gelaufen`. Show the article in the field, but pass articles to `preflight --ignore` so duplicates are still found.
- **Different senses, different cards.** `Bank (bench)` and `Bank (bank)` are not duplicates. Disambiguate in the prompt.
- **Grammar as cloze sentences.** For example `Je {{c1::suis allé}} au marché hier. (aller, passé composé)`.
- **Pictures and audio help** once media is available. Don't invent pronunciation guides.

## Formatting

- Use plain HTML: `<b>` for the key term, `<br>` for line breaks, `<code>` for code.
- No inline styles. Styling belongs in the note type's CSS.
- Escape `<`, `>` and `&` in code samples. Keep code cards under about 10 lines.
- Math: use MathJax `\( … \)` inline and `\[ … \]` for display.

## Sources

- P. Wozniak, *Effective learning: Twenty rules of formulating knowledge*: https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge
- A. Matuschak, *How to write good prompts*: https://andymatuschak.org/prompts/
- Anki manual, *Getting started* and *Editing*: https://docs.ankiweb.net/
