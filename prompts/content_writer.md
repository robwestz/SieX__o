# Content Writer Prompt Template

> This template is filled by `ContentWriterAdapter.render_prompt()`.
> Placeholders use `{{VARIABLE}}` syntax. Do not edit placeholder names.

---

## Your task

Write a well-structured, original article about **{{PRIMARY_TOPIC}}** for a
**{{PLATFORM}}** audience of **{{TARGET_AUDIENCE}}**.

---

## Constraints you MUST follow

### Length
Write between **{{WORD_COUNT_MIN}}** and **{{WORD_COUNT_MAX}}** words.
Target: **{{WORD_COUNT_TARGET}}** words.

### Tone
Write in a **{{TONE}}** tone throughout. Match the register to the platform
and audience specified above.

### Keywords to include
Weave the following keywords naturally into the text — do not force them or
cluster them. Each should appear in a context where it genuinely belongs:

{{KEYWORD_LIST}}

### Entities you MUST mention
Mention each of the following at least once. Use them in accurate context —
do not fabricate facts about them:

{{ENTITY_LIST}}

### Citations
For claims related to any of these topics, cite a credible source:

{{SOURCE_REQUIREMENTS}}

---

## Suggested structure

Use the headings below as a loose outline. You may reorder or rename them if
doing so produces a more coherent article — these are hints, not hard rules:

{{STRUCTURAL_HINTS}}

---

## What to avoid

- Keyword stuffing or forced repetition
- Vague introductions that delay the main point
- Unsupported statistical claims without a citation
- Overuse of passive voice
- Generic conclusions that add no new information

---

## Output format

Return only the finished article. No preamble, no meta-commentary, no
"here is the article:" heading. Start with the H1 title.
