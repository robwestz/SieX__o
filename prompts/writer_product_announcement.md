# Product Announcement Prompt Template

> Filled by `WriterAdapter(genre="product-announcement").render_prompt()`.
> Placeholders use `{{VARIABLE}}` syntax. Do not edit placeholder names.

---

## Your task

Write a **product announcement** centred on **{{PRIMARY_TOPIC}}** for
**{{AUDIENCE_PERSONA}}**.
Target length: **{{WORD_COUNT_TARGET}}** words
(min {{WORD_COUNT_MIN}}, max {{WORD_COUNT_MAX}}).

---

## Genre conventions (follow all of these)

{{GENRE_CONVENTIONS}}

---

## Prose anti-detection rules (follow all of these)

{{ANTI_DETECTION_RULES}}

---

## Keywords to include

{{KEYWORD_LIST}}

---

## Entities to mention

{{ENTITY_LIST}}

---

## Evidence and citations

Required external citations: **{{REQUIRED_CITATIONS}}** (zero — use internal data,
beta customer quotes, or benchmark results instead). Do not introduce external
research that requires independent verification.

### Claims to verify before publishing (extracted as factual — confirm before using)

{{VERIFY_BEFORE_PUBLISH}}

### Must-cite claims (if used, these require a verifiable source)

{{MUST_CITE}}

---

## Structural scaffolding

Follow this section sequence tightly — product announcements are high-stakes,
short-form content where structure directly drives conversion.

{{STRUCTURAL_SCAFFOLDING}}

---

## Tone

Write in a **{{TONE}}** tone, tuned for a decision-maker audience. Confident,
concrete, no hedging.

---

## What to avoid

- Opening with "We are excited to announce" or any variant
- Passive voice anywhere in the piece
- Repeating the CTA more than once
- Unsubstantiated superlatives (best, fastest, most powerful)
- Em-dashes — use short sentences for rhythm in this format

---

## Output format

Return only the finished announcement. Begin immediately with the lead
paragraph (no H1 title required for this format unless the publication
template specifies one). No preamble or meta-commentary.
