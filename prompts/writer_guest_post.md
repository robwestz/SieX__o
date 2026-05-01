# Guest Post Prompt Template

> Filled by `WriterAdapter(genre="guest-post").render_prompt()`.
> Placeholders use `{{VARIABLE}}` syntax. Do not edit placeholder names.

---

## Your task

Write a **guest post** about **{{PRIMARY_TOPIC}}** for an audience of
**{{AUDIENCE_PERSONA}}**. Target length: **{{WORD_COUNT_TARGET}}** words
(min {{WORD_COUNT_MIN}}, max {{WORD_COUNT_MAX}}).

---

## Genre conventions (follow all of these)

{{GENRE_CONVENTIONS}}

---

## Prose anti-detection rules (follow all of these)

{{ANTI_DETECTION_RULES}}

---

## Keywords to include naturally

{{KEYWORD_LIST}}

---

## Entities you MUST mention at least once

{{ENTITY_LIST}}

---

## Required citations: {{REQUIRED_CITATIONS}}

Cite credible sources (original research, industry report, expert interview)
for any statistical or factual claim. Use Author (Year) format or linked
anchor text. Avoid Wikipedia and unsourced blog posts.

### Source grounding — MUST cite (add a real source URL for each)

{{MUST_CITE}}

### Verify before publishing (check these claims against primary sources)

{{VERIFY_BEFORE_PUBLISH}}

---

## Structural scaffolding

Use the section map below as your outline. You may adjust titles and blend
sections if it improves flow — these are guides, not rigid containers.

{{STRUCTURAL_SCAFFOLDING}}

---

## Tone

Write in a **{{TONE}}** tone. Match the editorial register of the host
publication — authoritative but accessible.

---

## What to avoid

- Starting with "I" or a self-referential sentence
- Announcing what you are about to say instead of saying it
- More than one direct CTA in the piece
- Superlatives without data to back them up
- Lists as the primary structural device — use prose paragraphs as default

---

## Output format

Return only the finished article. Begin with the H1 title. No preamble,
no meta-commentary, no "here is the guest post" heading.
