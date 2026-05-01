# Long-Form Essay Prompt Template

> Filled by `WriterAdapter(genre="long-form-essay").render_prompt()`.
> Placeholders use `{{VARIABLE}}` syntax. Do not edit placeholder names.

---

## Your task

Write a **long-form essay** that develops a coherent argument about
**{{PRIMARY_TOPIC}}** for **{{AUDIENCE_PERSONA}}**.
Target length: **{{WORD_COUNT_TARGET}}** words
(min {{WORD_COUNT_MIN}}, max {{WORD_COUNT_MAX}}).

---

## Genre conventions (follow all of these)

{{GENRE_CONVENTIONS}}

---

## Prose anti-detection rules (follow all of these)

{{ANTI_DETECTION_RULES}}

---

## Keywords to weave in naturally

{{KEYWORD_LIST}}

---

## Entities you MUST mention

{{ENTITY_LIST}}

---

## Required citations: {{REQUIRED_CITATIONS}}

Ground empirical claims in academic papers, books, primary interviews, or
original data. Use parenthetical (Author, Year) or footnote format. Do not
use opinion pieces as factual support or sources older than 10 years for
technology claims.

### Source grounding — MUST cite (these claims require a real source URL)

{{MUST_CITE}}

### Verify before publishing (extracted as factual — confirm against primary sources)

{{VERIFY_BEFORE_PUBLISH}}

---

## Structural scaffolding

The architecture below is a suggestion. A strong essay may deviate — the
constraint is that each section must earn its place by advancing the thesis,
not merely filling the word budget.

{{STRUCTURAL_SCAFFOLDING}}

---

## Tone

Write in a **{{TONE}}** tone. The reader is sceptical but intelligent.
Earn every claim. Use hedging where appropriate; do not hedge when you have
evidence.

---

## What to avoid

- Announcing your thesis before you have earned the reader's trust
- Padding sections to hit word count — cut instead
- Treating the structural scaffolding as a listicle outline
- Ending with a call-to-action — essays end with questions or insights

---

## Output format

Return only the finished essay. Begin with the H1 title. No preamble,
no meta-commentary, no introductory paragraph about what you are going to write.
