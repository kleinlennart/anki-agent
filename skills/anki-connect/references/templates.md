# Note types and layouts

Anki renders each card as a small web page: HTML templates with `{{Field}}` placeholders, plus CSS and optional JS. New note types are where an agent adds the most value. Existing ones hold the user's review history, so treat them with care.

## Rules

- **New, not modified.** Create a new note type instead of editing one the agent doesn't own. To improve an agent-owned type that already has reviewed cards, propose either a non-structural edit or a new version (for example `Vocab v2`, with `notes.planConversion`/`notes.convert`). Both are tier 3.
- **Mark ownership.** Start the CSS with `/* created-by: anki-connect agent skill */`, and keep the marker in every later edit.
- **Check before editing:** `notetype '<name>'` must report `safeToEdit: true`.
  - `noteTypes.update` changes CSS, name and sort field.
  - `noteTypes.editStructure` with `updateTemplate` changes template HTML and is non-destructive.
  - `noteTypes.editStructure` with `add*`, `remove*` or `move*` changes fields and templates. `removeField` and `removeTemplate` delete content or cards, so they are always tier 3.
  - Run `help noteTypes.editStructure --depth 12` for the edit shapes.
- **Name fields clearly** (`Word`, `Meaning`, `Example`, `Source`) and set `sortField` to the main one. Add a `Source` or `Extra` field when it's useful.

## Portability

Cards must work on Anki Desktop, AnkiDroid, AnkiMobile and AnkiWeb:

- No network. No CDNs, web fonts, remote images or `fetch`. Put assets in the media folder (`media.store`) with filenames starting `_` so Anki keeps them, e.g. `_vocab.js`.
- JS is optional enhancement only: the card must stay readable and answerable with JS disabled. Wrap scripts so they run once per card, since some clients reuse the web view.
- Support night mode with `.nightMode` / `.night_mode` selectors, and use CSS variables for colors.
- Mobile first: relative units, `max-width` on images, no fixed widths, tap targets of 44px or more.
- Use `{{FrontSide}}` on the back, and `<hr id=answer>` so Anki scrolls to the answer.
- Use conditional sections (`{{#Example}}…{{/Example}}`) so empty fields leave no blank boxes.
- Escape nothing in templates. Field content is already HTML.

## Previewing a layout

1. Create the note type with `noteTypes.create`. This is tier 2: preview the field list and describe the layout.
2. Add one realistic sample note, tagged `agent`, in the deck `agent-scratch`.
3. `call cards.render '{"id":"<cardId>"}'`, and check the returned HTML for broken placeholders.
4. `call browser.open '{"query":"nid:<noteId>"}'`, then ask the user to look at the preview pane, including on their phone after a sync if mobile matters.
5. Iterate: `noteTypes.update` for CSS, `editStructure` + `updateTemplate` for HTML, then render again. The type is still `safeToEdit` because the sample has no reviews.
6. Once the user approves, delete the sample note and the scratch deck, if it's empty.

## Starter layout (Q&A with context and source)

```html
<!-- Front -->
<div class="card-wrap">
  <div class="prompt">{{Front}}</div>
  {{#Context}}<div class="context">{{Context}}</div>{{/Context}}
</div>

<!-- Back -->
{{FrontSide}}
<hr id=answer>
<div class="answer">{{Back}}</div>
{{#Source}}<div class="source">{{Source}}</div>{{/Source}}
```

```css
/* created-by: anki-connect agent skill */
.card { --fg:#1f2328; --muted:#6e7781; --accent:#0969da;
  font-family: system-ui, sans-serif; font-size: 1.25rem; line-height: 1.5;
  color: var(--fg); text-align: left; padding: 1rem; }
.nightMode.card, .night_mode .card { --fg:#e6edf3; --muted:#8d96a0; --accent:#4493f8; }
.card-wrap, .answer, .source { max-width: 40rem; margin: 0 auto; }
.prompt { font-weight: 600; }
.context { color: var(--muted); font-size: .9em; margin-top: .25rem; }
.answer b { color: var(--accent); }
.source { color: var(--muted); font-size: .75em; margin-top: 1rem; }
img { max-width: 100%; height: auto; }
```

## Ideas that work well

- **Vocabulary:** word with gender colour, example sentence, the cloze target highlighted, and an optional hint revealed on tap.
- **Code:** monospace block with syntax colouring done in CSS classes, and a "predict the output" prompt.
- **Concepts:** a prompt plus "explain to a friend" self-check bullets on the back.
- **Diagrams:** an SVG image stored in media, with labels cloze-deleted as separate fields.
