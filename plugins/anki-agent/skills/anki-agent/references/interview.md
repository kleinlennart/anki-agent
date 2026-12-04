# Preferences interview

The interview is optional and takes about 2 minutes. Offer it once when `~/.config/anki-agent/preferences.md` doesn't exist. Ask the questions together in one message, accept short answers, and skip anything the user doesn't care about. Use multiple-choice questions where the agent supports them.

Ask only about things that change good cards. Don't ask about "learning styles" (visual/auditory): matching cards to them isn't supported by evidence.

## Questions

1. **Goals.** What are you learning, and why? For example: exam on a date, language for living abroad, staying current in your field.
2. **Level.** Beginner, intermediate or advanced in each area? This changes how much context cards need.
3. **Time.** About how many minutes a day do you review? This sets how many new cards are sensible.
4. **Languages.** What language should prompts and answers be in? For language learning: your native language, the target language, and recognition only or production too.
5. **Format.** Short Q&A, cloze sentences or a mix? Any note types or decks to always use?
6. **Frustrations.** What made Anki fail for you before? Typical answers: too many cards, cards too long, boring, forgetting context.

## Saving

Write the answers as short Markdown, filling in only what the user said:

```markdown
# Anki preferences
- Goals: French B1 by June (moving to Lyon); ML papers for work
- Level: French A2; ML advanced
- Daily time: 20 min → about 10 new cards/day total
- Languages: prompts in English, French production cards wanted
- Format: cloze for grammar, Basic for vocab; deck Français::A2, note type Basic (and reversed card)
- Avoid: long answers, cards without example sentences
- Duplicate check ignore words (fr): le,la,les,l,un,une,des
```

Save it to `~/.config/anki-agent/preferences.md`, creating the folder if needed. Show the user the file and tell them they can edit it any time. Update it when the user states a lasting preference ("always…", "never…").
