"""
WriterAdapter — SIE-X adapter for genre-aware AI writing.

Converts a PipelineResult into smart_constraints that drive a writer-tool LLM.
Unlike ContentWriterAdapter (generic), WriterAdapter encodes GENRE CONVENTIONS —
the key insight from the writer-tool blueprint: output indistinguishable from a
human expert writer requires baking in structural and craft rules per genre.

Genres supported
----------------
    general              — fallback, no genre-specific scaffolding
    guest-post           — hook structure, authority signals, CTA, link context
    long-form-essay      — thesis-evidence-conclusion, section depth, citation density
    product-announcement — problem-solution-proof, feature-benefit mapping, social proof

Constraint fields added beyond ContentWriterAdapter
----------------------------------------------------
    genre_conventions        — dict of genre-specific structural and craft rules
    anti_detection_rules     — list of actionable structural variety instructions
    source_grounding         — must_cite / verify_before_publish split from keywords
    structural_scaffolding   — ordered section plan with word budgets per genre

Plus all ContentWriterAdapter fields:
    semantic_keywords, must_mention_entities, tone, structural_hints,
    source_requirements, length_guidance

Pairs with: D:/sie_x/prompts/writer_guest_post.md
            D:/sie_x/prompts/writer_long_form_essay.md
            D:/sie_x/prompts/writer_product_announcement.md

Usage::

    import sys
    sys.path.insert(0, "D:/")

    from sie_x.core.simple_engine import SimpleSemanticEngine
    from sie_x.core.pipeline import Pipeline, ExtractStep
    from sie_x.adapters.writer import WriterAdapter

    engine = SimpleSemanticEngine()
    result = Pipeline("w").add_step(ExtractStep(engine)).run_sync(
        "Machine learning is transforming how healthcare providers diagnose diseases."
    )
    adapter = WriterAdapter("guest-post")
    output = adapter.adapt(result)
    print(output.constraints["genre_conventions"]["hook_structure"])
    print(len(output.constraints["anti_detection_rules"]))   # >= 6
    print(output.constraints["source_grounding"]["must_cite"])
"""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any

from sie_x.adapters.base import AdapterOutput, AdapterRegistry, BaseAdapter
from sie_x.adapters.content_writer import ContentWriterAdapter
from sie_x.core.models import Keyword
from sie_x.core.pipeline import PipelineResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Supported genres
# ---------------------------------------------------------------------------

GENRES = frozenset({"general", "guest-post", "long-form-essay", "product-announcement"})

# ---------------------------------------------------------------------------
# Keyword type sets (mirrors content_writer.py)
# ---------------------------------------------------------------------------

_ENTITY_TYPES = frozenset({"PERSON", "ORG", "LOC", "GPE", "PRODUCT", "WORK_OF_ART", "EVENT"})
_CITATION_TYPES = frozenset({"STAT", "CLAIM", "FINDING", "STUDY", "PERSON", "ORG"})
_MUST_CITE_TYPES = frozenset({"STAT", "CLAIM", "FINDING", "STUDY"})
_VERIFY_TYPES = frozenset({"ORG", "PRODUCT", "PERSON"})
_SEMANTIC_THRESHOLD = 0.40
_CITATION_THRESHOLD = 0.50
_ENTITY_THRESHOLD = 0.65

# ---------------------------------------------------------------------------
# ChatGPT-isms banned by the writer-tool blueprint
# ---------------------------------------------------------------------------

_CHATGPTISMS = [
    "delve", "landscape", "in conclusion", "it's worth noting",
    "it is important to note", "at the end of the day", "game-changer",
    "ever-evolving", "dive deep", "in today's world", "needless to say",
    "to summarize", "as we can see", "it goes without saying",
    "in summary", "utilize", "leverage (as a verb)", "impactful",
]

# ---------------------------------------------------------------------------
# Genre conventions — substantive craft rules, NOT generic advice
# ---------------------------------------------------------------------------

_GENRE_CONVENTIONS: dict[str, dict[str, Any]] = {
    "guest-post": {
        "hook_structure": (
            "Open with a counter-intuitive claim, a concrete number, or a "
            "scene-setting anecdote in the first 40 words. Do NOT open with "
            "'Have you ever...', 'In today's world...', or any variation that "
            "names the topic before earning attention."
        ),
        "authority_signals": (
            "Establish author authority in the second paragraph via exactly one "
            "of: (a) a specific data point the practitioner knows from direct "
            "experience, (b) a named methodology with a measurable outcome, or "
            "(c) a result with specific numbers. Avoid credential-listing "
            "('I have 10 years of experience') — results, not biography."
        ),
        "cta_placement": (
            "Place the primary CTA in the final paragraph only. Secondary CTAs "
            "(soft suggestions) may appear once after the midpoint section. "
            "CTAs must be action-anchored with an immediate result: "
            "'Download the checklist' not 'Learn more'. Never open or close "
            "a section with a CTA — it signals promotional intent to editors."
        ),
        "link_context_rules": (
            "Every outbound link requires a reason-for-linking sentence immediately "
            "before the anchor. The anchor text must be a natural noun phrase from "
            "the surrounding sentence — not an isolated phrase inserted mid-sentence. "
            "Test: remove the anchor text; the sentence must still read naturally. "
            "Max density: 1 external link per 300 words."
        ),
        "section_count": "5–7 sections",
        "ideal_word_count": "1200–1800",
        "editorial_voice": (
            "Match the editorial voice of the target publication, not the author's "
            "blog. Guest posts that sound like the author's other content get "
            "rejected. Read 3 published pieces on the target site first."
        ),
        "opening_banned_phrases": [
            "In today's fast-paced world",
            "Have you ever wondered",
            "In this article, I will",
            "It's no secret that",
            "We are excited to share",
        ],
    },
    "long-form-essay": {
        "thesis_construction": (
            "The thesis must appear in the final sentence of the opening paragraph. "
            "It must be falsifiable — a claim that a reasonable person could disagree with. "
            "Do NOT write a thesis that describes what the essay covers "
            "('In this essay, I will explore...'). Format: 'X is true because Y, "
            "which means Z for the reader.' The reader should be able to argue against it."
        ),
        "evidence_integration": (
            "Each body section follows claim → evidence → analysis → implication. "
            "Evidence must be sourced (see source_grounding). Analysis must be the "
            "author's interpretation, not a restatement of the evidence. "
            "Implication connects back to the thesis — not a generic 'this matters' "
            "statement, but a specific consequence for the reader or the field."
        ),
        "section_depth_requirements": (
            "Each section requires minimum 300 words and must contain: "
            "(1) at least one citation anchor, (2) at least one concrete example "
            "with specifics (names, numbers, dates), (3) at least one sentence that "
            "acknowledges complexity. Avoid single-sentence paragraphs except for "
            "rhetorical emphasis — max one per section."
        ),
        "citation_density": (
            "Minimum 1 citation per 400 words in the body sections. Citations must be "
            "inline-style (Author, Year) or hyperlinked — choose one format and "
            "maintain consistency throughout. Do not use ibid. Never cite Wikipedia "
            "as a primary source. Secondary sources must be traced to primary."
        ),
        "section_count": "3–5 long sections",
        "ideal_word_count": "2000–3500",
        "conclusion_rule": (
            "The conclusion must synthesize, not summarize. It should introduce exactly "
            "one forward-looking implication or productive open question. The final "
            "sentence should echo the thesis without repeating it word-for-word. "
            "No new evidence in the conclusion — all evidence goes in body sections."
        ),
        "counterargument_requirement": (
            "Include at least one counterargument and rebut it with evidence. Place it "
            "after the second body section. Steelman the objection — use the strongest "
            "version, not a strawman. AI-generated essays rarely include genuine "
            "counterarguments; this is a strong human-writing signal."
        ),
    },
    "product-announcement": {
        "problem_framing": (
            "Open with the problem, not the product. First paragraph identifies the "
            "painful status quo in concrete terms: use a specific number, a named "
            "scenario, or a dollar/time cost. The product name appears no earlier "
            "than paragraph 2. 'We are excited to announce' is forbidden as an opener."
        ),
        "feature_benefit_mapping": (
            "Each feature maps to exactly one benefit using the structure: "
            "'[Feature] eliminates [Problem]' or '[Feature] means [Customer Outcome]'. "
            "Benefits are outcomes, not capabilities. 'Faster exports' is a capability. "
            "'Your client gets the file before their 9am meeting' is an outcome. "
            "Never list more than 3 features without a bridging sentence."
        ),
        "proof_construction": (
            "Social proof placement: after solution mapping, before the CTA. "
            "Proof must be specific: a named customer + a measured result, or "
            "a verifiable benchmark. Avoid generic testimonials ('It changed how we work'). "
            "Specific: '512 teams at Acme Corp reduced report generation from 4 hours to 12 minutes.'"
        ),
        "cta_placement": (
            "Single, direct CTA in the final paragraph. No multiple CTAs in "
            "product announcements. CTA must specify both the action and the "
            "immediate result the user gets: 'Start your free trial — first "
            "project ready in 10 minutes.' End with a verb, not a noun."
        ),
        "section_count": "4 short sections",
        "ideal_word_count": "400–700",
        "tone_rule": (
            "Confident, not hypey. Avoid all superlatives ('the best', 'revolutionary', "
            "'game-changing', 'most powerful') without specific substantiation. "
            "Let the proof section carry the persuasion — the copy is the container, "
            "not the argument. No em-dashes — use short sentences instead."
        ),
    },
    "general": {
        "overview": (
            "No genre-specific conventions enforced. Apply the anti_detection_rules, "
            "source_grounding, and structural_scaffolding as specified. Use the "
            "structural_hints from keyword extraction as your loose outline."
        ),
        "section_count": "4–6 sections",
        "ideal_word_count": "800–1500",
        "default_rule": (
            "Write for a reader who is intelligent but unfamiliar with jargon. "
            "Every technical term introduced must be defined in the same paragraph. "
            "Cite claims that a reader might dispute."
        ),
    },
}

# ---------------------------------------------------------------------------
# Anti-detection rules — actionable instructions, not generic advice
# ---------------------------------------------------------------------------

_ANTI_DETECTION_BASE: list[dict[str, str]] = [
    {
        "rule": "sentence_length_variation",
        "instruction": (
            "Vary sentence length in every paragraph: mix 6–10 word sentences with "
            "20–28 word sentences. A paragraph of 5 sentences must not have more than "
            "2 sentences in the same length band. This is the single strongest structural "
            "signal separating human from AI prose — uniform sentence length is the "
            "primary detection heuristic used by Originality.ai."
        ),
    },
    {
        "rule": "domain_jargon_anchoring",
        "instruction": (
            "Use domain-specific jargon from the semantic_keywords list, not generic "
            "filler vocabulary. Generic filler: 'utilize', 'leverage', 'impactful', "
            "'robust solution'. Domain anchoring: use the exact technical terms extracted "
            "from the source material — these are terms a human expert in this space would "
            "use naturally. Filler vocabulary with no technical referent is a strong "
            "AI-detection marker."
        ),
    },
    {
        "rule": "source_grounded_facts",
        "instruction": (
            "Every factual claim must trace to source_grounding.must_cite or be "
            "presented explicitly as the author's interpretation. Hallucinated statistics "
            "are the highest-confidence AI-detection signal because fact-checkers catch "
            "them within minutes. When a fact cannot be verified: hedge explicitly "
            "('as of [date]', 'reportedly') or omit the claim entirely."
        ),
    },
    {
        "rule": "banned_chatgptisms",
        "instruction": (
            "Never use these words or phrases: "
            + ", ".join(f'"{w}"' for w in _CHATGPTISMS)
            + ". These are the highest-frequency AI-generated text markers tracked by "
            "Originality.ai and GPTZero. Their presence alone raises the AI probability "
            "score regardless of other content quality."
        ),
    },
    {
        "rule": "paragraph_opening_variety",
        "instruction": (
            "Do not start consecutive paragraphs with the same grammatical structure. "
            "Hard limit: no more than 2 paragraphs per section may open with 'The', "
            "'This', or 'It'. Vary with: direct claims, transitional phrases, "
            "sub-questions, inverted subjects, or concrete scenarios."
        ),
    },
]

_ANTI_DETECTION_GENRE: dict[str, list[dict[str, str]]] = {
    "guest-post": [
        {
            "rule": "link_naturalness_test",
            "instruction": (
                "Every sentence containing an outbound link must pass the removal test: "
                "delete the anchor text and the sentence must still read naturally and "
                "make sense. Over-engineered link sentences ('For more information on X, "
                "you can visit this helpful resource about Y') are the clearest signal "
                "of AI-written guest posts to experienced editors."
            ),
        },
        {
            "rule": "practitioner_specificity",
            "instruction": (
                "Include at least two first-person observations specific to a practitioner's "
                "experience. Not 'many experts say' but 'when we ran this configuration for "
                "a SaaS client with a 30-day trial model, we saw X'. Fabricated specificity "
                "reads as more human than accurate generality — the particularity signals "
                "lived experience."
            ),
        },
    ],
    "long-form-essay": [
        {
            "rule": "authentic_transitions",
            "instruction": (
                "Transitions between sections must reference specific content from the "
                "previous section — not generic connectors ('Next, we will look at...'). "
                "Example: 'That gap in the longitudinal data — the missing 10-year follow-up "
                "— is precisely what makes the next finding surprising.' The transition "
                "carries the argumentative thread."
            ),
        },
        {
            "rule": "sentence_fragment_use",
            "instruction": (
                "Use exactly one intentional sentence fragment per essay for rhetorical "
                "effect, placed at a moment of emphasis. 'No. Not yet.' or 'Three years. "
                "No results.' Fragments signal deliberate control of prose rhythm — "
                "AI models rarely produce them because they violate grammatical completeness."
            ),
        },
    ],
    "product-announcement": [
        {
            "rule": "concrete_quantification",
            "instruction": (
                "Replace all vague quantifiers with specific numbers wherever possible. "
                "Not 'saves time' but 'saves 4 hours per week'. Not 'many customers' but "
                "'312 teams in the first month'. Not 'faster' but '3x faster than the "
                "previous workflow'. Numbers signal research and specificity — vague "
                "quantifiers signal AI-generated marketing copy."
            ),
        },
        {
            "rule": "active_present_tense",
            "instruction": (
                "Use present tense for all capability statements: 'you can now X', not "
                "'X will allow you to do Y'. Passive voice is forbidden in this format. "
                "Future tense ('will enable', 'will allow') signals vaporware; "
                "present tense signals a shipped product."
            ),
        },
    ],
    "general": [],
}

# ---------------------------------------------------------------------------
# Length guidance per genre
# ---------------------------------------------------------------------------

_GENRE_LENGTH: dict[str, dict[str, int]] = {
    "guest-post":           {"min": 1200, "target": 1500, "max": 1800},
    "long-form-essay":      {"min": 2000, "target": 2600, "max": 3500},
    "product-announcement": {"min": 400,  "target": 550,  "max": 700},
    "general":              {"min": 800,  "target": 1100, "max": 1500},
}

# ---------------------------------------------------------------------------
# Structural scaffolding builders per genre
# ---------------------------------------------------------------------------

def _make_guest_post_scaffold(clusters: list[list[str]]) -> list[dict[str, Any]]:
    def cluster(i: int) -> list[str]:
        return clusters[i] if i < len(clusters) else []

    return [
        {
            "section": 1,
            "title": "Hook + Problem Statement",
            "purpose": (
                "Establish the counter-intuitive claim or concrete scenario. "
                "Make the reader need to know what comes next. No heading — "
                "flows directly into the article."
            ),
            "keyword_cluster": cluster(0),
            "approximate_words": 150,
            "citation_required": False,
            "notes": "Max 2 paragraphs. First sentence carries the hook. No generic openers.",
        },
        {
            "section": 2,
            "title": "Authority + Context",
            "purpose": (
                "Establish why this perspective is credible. Provide the analytical "
                "frame the rest of the article will use."
            ),
            "keyword_cluster": cluster(1),
            "approximate_words": 200,
            "citation_required": True,
            "notes": "One data point or case reference. First outbound link may appear here.",
        },
        {
            "section": 3,
            "title": "Core Argument — Part 1",
            "purpose": "First substantive claim with evidence. Resolves the problem from section 1.",
            "keyword_cluster": cluster(2),
            "approximate_words": 300,
            "citation_required": True,
            "notes": "Primary keyword cluster placement. Primary outbound link context here.",
        },
        {
            "section": 4,
            "title": "Core Argument — Part 2",
            "purpose": "Deepen or complicate the first argument. Introduce nuance that makes it non-obvious.",
            "keyword_cluster": cluster(3),
            "approximate_words": 300,
            "citation_required": False,
            "notes": "Secondary keyword cluster. Include counterpoint the author rebuts.",
        },
        {
            "section": 5,
            "title": "Practical Implications",
            "purpose": "What the reader should do differently. Actionable, specific, numbered if useful.",
            "keyword_cluster": cluster(4),
            "approximate_words": 250,
            "citation_required": False,
            "notes": "3–5 concrete recommendations. No CTAs in this section.",
        },
        {
            "section": 6,
            "title": "Conclusion + CTA",
            "purpose": "Synthesize the argument. One forward-looking thought. Primary CTA.",
            "keyword_cluster": [],
            "approximate_words": 150,
            "citation_required": False,
            "notes": "Do not summarize — synthesize. CTA must be action-anchored.",
        },
    ]


def _make_essay_scaffold(clusters: list[list[str]]) -> list[dict[str, Any]]:
    def cluster(i: int) -> list[str]:
        return clusters[i] if i < len(clusters) else []

    return [
        {
            "section": 1,
            "title": "Opening + Thesis",
            "purpose": (
                "Establish the intellectual stakes. Final sentence is the falsifiable thesis. "
                "Scene, question, or paradox — not a definition or summary."
            ),
            "keyword_cluster": cluster(0),
            "approximate_words": 350,
            "citation_required": False,
            "notes": "No subheadings. Thesis is the last sentence. No new evidence here.",
        },
        {
            "section": 2,
            "title": "Primary Evidence",
            "purpose": "Strongest empirical or analytical support for the thesis.",
            "keyword_cluster": cluster(1),
            "approximate_words": 700,
            "citation_required": True,
            "notes": "claim → evidence → analysis → implication. Minimum 2 citations.",
        },
        {
            "section": 3,
            "title": "Counterargument",
            "purpose": "Steelman the strongest objection to the thesis. Engage honestly, then rebut with evidence.",
            "keyword_cluster": cluster(2),
            "approximate_words": 600,
            "citation_required": True,
            "notes": "Counterargument citation is often the strongest in the essay. Do not strawman.",
        },
        {
            "section": 4,
            "title": "Synthesis",
            "purpose": (
                "Reconcile the evidence and the complication. Show how the thesis holds "
                "despite the objection. Author's analytical voice is strongest here."
            ),
            "keyword_cluster": cluster(3),
            "approximate_words": 600,
            "citation_required": False,
            "notes": "Fewer citations, more interpretation. Author's argument, not evidence recitation.",
        },
        {
            "section": 5,
            "title": "Conclusion + Implication",
            "purpose": "Echo thesis without repeating it. Introduce one open question or forward implication.",
            "keyword_cluster": [],
            "approximate_words": 350,
            "citation_required": False,
            "notes": "No new evidence. One forward-looking thought. End on a strong final sentence.",
        },
    ]


def _make_announcement_scaffold(clusters: list[list[str]]) -> list[dict[str, Any]]:
    def cluster(i: int) -> list[str]:
        return clusters[i] if i < len(clusters) else []

    return [
        {
            "section": 1,
            "title": "Problem (Before State)",
            "purpose": (
                "Describe the painful status quo in concrete terms. "
                "No product mention yet. One specific scenario or number."
            ),
            "keyword_cluster": cluster(0),
            "approximate_words": 100,
            "citation_required": False,
            "notes": "Forbidden opener: 'We are excited to announce'. Problem first, product second.",
        },
        {
            "section": 2,
            "title": "Solution (The Product)",
            "purpose": "Introduce the product and map each feature to exactly one customer outcome.",
            "keyword_cluster": cluster(1),
            "approximate_words": 150,
            "citation_required": False,
            "notes": "Max 3 features. Feature → outcome mapping. No capability-only statements.",
        },
        {
            "section": 3,
            "title": "Proof",
            "purpose": "Named customer + measured result, or verifiable benchmark. Not a generic testimonial.",
            "keyword_cluster": cluster(2),
            "approximate_words": 150,
            "citation_required": True,
            "notes": "Skip this section if no specific proof exists — vague proof is worse than none.",
        },
        {
            "section": 4,
            "title": "CTA",
            "purpose": "Single action with immediate result specified. End with a verb.",
            "keyword_cluster": [],
            "approximate_words": 80,
            "citation_required": False,
            "notes": "One CTA only. No fluff after the CTA sentence.",
        },
    ]


def _make_general_scaffold(clusters: list[list[str]]) -> list[dict[str, Any]]:
    def cluster(i: int) -> list[str]:
        return clusters[i] if i < len(clusters) else []

    titles = ["Introduction", "Core Concepts", "Analysis", "Practical Application", "Conclusion"]
    purposes = [
        "Establish the topic and why it matters. End with the main claim.",
        "Define the key concepts from the keyword extraction.",
        "Analytical examination of the core topic with evidence.",
        "Actionable takeaways the reader can apply.",
        "Synthesize the argument with one forward-looking thought.",
    ]
    n = min(5, max(3, len(clusters) if clusters else 4))
    return [
        {
            "section": i + 1,
            "title": titles[i],
            "purpose": purposes[i],
            "keyword_cluster": cluster(i),
            "approximate_words": 220,
            "citation_required": i in (1, 2),
        }
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# WriterAdapter
# ---------------------------------------------------------------------------

class WriterAdapter(BaseAdapter):
    """
    Genre-aware adapter that produces writer-tool-grade smart_constraints.

    Extends the 6 base ContentWriterAdapter fields with 4 writer-specific fields:

    genre_conventions
        Dict of structural and craft rules specific to the genre.
        These encode the prompting expertise that non-expert users lack.
        Values are substantive (hook structure, thesis rules, CTA placement)
        rather than generic advice.

    anti_detection_rules
        List of dicts with 'rule' key and 'instruction' key.
        Base rules shared across all genres (sentence length variation, banned
        ChatGPT-isms, source grounding, etc.) plus genre-specific rules
        (link naturalness test for guest-post, sentence fragments for essays, etc.).

    source_grounding
        Dict with:
        - must_cite: keywords requiring a real source URL (STAT/FINDING/CLAIM/STUDY
          with confidence >= 0.60). Hallucinated statistics are the #1 detection signal.
        - verify_before_publish: factual-sounding keywords from extraction
          (ORG/PRODUCT/PERSON) that need verification before the content ships.

    structural_scaffolding
        Ordered list of section dicts. Each section specifies: title, purpose,
        keyword_cluster (texts from extraction), approximate_words, citation_required,
        and notes. Section count is genre-aware:
        - guest-post: 6 sections
        - long-form-essay: 5 sections
        - product-announcement: 4 sections
        - general: 3–5 sections

    Args:
        genre: One of 'general', 'guest-post', 'long-form-essay',
               'product-announcement'. Defaults to 'general'. Unknown genres
               fall back to 'general' with a warning.
        top_k: Max semantic keywords to surface (default 15).
        entity_threshold: Min confidence for must-mention entities (default 0.65).
    """

    def __init__(
        self,
        genre: str = "general",
        top_k: int = 15,
        entity_threshold: float = _ENTITY_THRESHOLD,
    ) -> None:
        if genre not in GENRES:
            logger.warning(
                "WriterAdapter: unknown genre %r, falling back to 'general'", genre
            )
            genre = "general"
        self.genre = genre
        self._top_k = top_k
        self._entity_threshold = entity_threshold
        self._base = ContentWriterAdapter(top_k=top_k, entity_threshold=entity_threshold)

    # ------------------------------------------------------------------
    # BaseAdapter interface
    # ------------------------------------------------------------------

    def get_domain(self) -> str:
        return f"writer-{self.genre}"

    def get_prompt_template_path(self) -> Path | None:
        template_map = {
            "guest-post":           "writer_guest_post.md",
            "long-form-essay":      "writer_long_form_essay.md",
            "product-announcement": "writer_product_announcement.md",
            "general":              "writer_guest_post.md",
        }
        filename = template_map[self.genre]
        return Path(__file__).parent.parent / "prompts" / filename

    def adapt(self, result: PipelineResult, context: dict = {}) -> AdapterOutput:
        """
        Produce genre-aware smart_constraints from a PipelineResult.

        Calls ContentWriterAdapter internally for the 6 base fields, then builds
        4 writer-specific fields on top: genre_conventions, anti_detection_rules,
        source_grounding, structural_scaffolding.

        Args:
            result:  Completed PipelineResult.
            context: Optional overrides:
                       genre (str)              — override instance genre
                       top_k (int)              — override keyword count
                       target_audience (str)    — injected into prompt_variables
                       platform (str)           — e.g. "industry blog", "Substack"
                       target_url (str)         — for guest-post link context
                       audience_persona (str)   — richer audience description
                       word_count (int)         — override genre length target

        Returns:
            AdapterOutput with 10 constraint fields (6 base + 4 writer) +
            populated prompt_variables.
        """
        genre = str(context.get("genre", self.genre))
        if genre not in GENRES:
            genre = self.genre

        warnings: list[str] = []
        issues = self.validate_result(result)
        warnings.extend(issues)

        keywords = result.keywords or []

        # --- Base constraints via ContentWriterAdapter ---
        base_output = self._base.adapt(result, context=context)
        base_constraints = base_output.constraints
        warnings.extend(base_output.warnings)

        # --- Genre conventions ---
        genre_conventions = _GENRE_CONVENTIONS.get(genre, _GENRE_CONVENTIONS["general"])

        # --- Anti-detection rules (base + genre-specific) ---
        anti_detection_rules: list[dict[str, str]] = list(_ANTI_DETECTION_BASE)
        anti_detection_rules.extend(_ANTI_DETECTION_GENRE.get(genre, []))

        # --- Source grounding from PipelineResult keywords ---
        source_grounding = self._build_source_grounding(keywords)

        # --- Keyword clusters for scaffolding ---
        clusters = self._build_keyword_clusters(keywords, genre)

        # --- Structural scaffolding ---
        structural_scaffolding = self._build_scaffolding(genre, clusters)

        # --- Genre-calibrated length guidance ---
        length_guidance = self._build_genre_length(genre, context)

        # --- Assemble all 10 constraint fields ---
        constraints: dict[str, Any] = {
            # 6 base fields (length_guidance overridden with genre values)
            "semantic_keywords":      base_constraints["semantic_keywords"],
            "must_mention_entities":  base_constraints["must_mention_entities"],
            "tone":                   base_constraints["tone"],
            "structural_hints":       base_constraints["structural_hints"],
            "source_requirements":    base_constraints["source_requirements"],
            "length_guidance":        length_guidance,
            # 4 writer-specific fields
            "genre_conventions":      genre_conventions,
            "anti_detection_rules":   anti_detection_rules,
            "source_grounding":       source_grounding,
            "structural_scaffolding": structural_scaffolding,
        }

        # --- Prompt variables ---
        semantic_kws = base_constraints["semantic_keywords"]
        primary_topic = semantic_kws[0]["text"] if semantic_kws else "the topic"
        keyword_list = ", ".join(k["text"] for k in semantic_kws[:8])
        entity_list = ", ".join(
            e["text"] for e in base_constraints["must_mention_entities"][:5]
        ) or "none identified"
        must_cite_str = ", ".join(source_grounding["must_cite"][:5]) or "none"
        verify_str = ", ".join(source_grounding["verify_before_publish"][:5]) or "none"
        scaffolding_lines = "\n".join(
            f"  Section {s['section']}: {s['title']} (~{s['approximate_words']} words)"
            for s in structural_scaffolding
        )
        anti_rules_str = "\n".join(
            f"- [{r['rule']}] {r['instruction']}" for r in anti_detection_rules
        )
        conventions_str = "\n".join(
            f"- {k}: {v}" for k, v in genre_conventions.items()
            if isinstance(v, str)
        )

        prompt_variables: dict[str, Any] = {
            "PRIMARY_TOPIC":          primary_topic,
            "KEYWORD_LIST":           keyword_list,
            "ENTITY_LIST":            entity_list,
            "TONE":                   base_constraints["tone"],
            "WORD_COUNT_TARGET":      str(length_guidance["target"]),
            "WORD_COUNT_MIN":         str(length_guidance["min"]),
            "WORD_COUNT_MAX":         str(length_guidance["max"]),
            "SOURCE_REQUIREMENTS":    ", ".join(base_constraints["source_requirements"][:5]) or "none",
            "TARGET_AUDIENCE":        str(context.get("target_audience", "professional readers")),
            "PLATFORM":               str(context.get("platform", "industry blog")),
            "GENRE":                  genre,
            "GENRE_SECTION_COUNT":    genre_conventions.get("section_count", "4–6 sections"),
            "STRUCTURAL_SCAFFOLDING": scaffolding_lines,
            "ANTI_DETECTION_RULES":   anti_rules_str,
            "GENRE_CONVENTIONS":      conventions_str,
            "MUST_CITE":              must_cite_str,
            "VERIFY_BEFORE_PUBLISH":  verify_str,
            "TARGET_URL":             str(context.get("target_url", "")),
            "AUDIENCE_PERSONA":       str(context.get("audience_persona", "informed professional")),
            "REQUIRED_CITATIONS":     str(
                {"guest-post": 2, "long-form-essay": 4, "product-announcement": 0, "general": 2}
                .get(genre, 2)
            ),
        }

        metadata: dict[str, Any] = {
            "genre":                      genre,
            "keyword_count_raw":          len(keywords),
            "keyword_count_used":         len(semantic_kws),
            "entity_count":               len(base_constraints["must_mention_entities"]),
            "must_cite_count":            len(source_grounding["must_cite"]),
            "verify_before_publish_count": len(source_grounding["verify_before_publish"]),
            "anti_detection_rule_count":  len(anti_detection_rules),
            "scaffold_section_count":     len(structural_scaffolding),
            "pipeline_name":              result.pipeline_name,
            "pipeline_errors":            result.errors,
        }

        logger.debug(
            "WriterAdapter[%s]: %d keywords → %d semantic, %d entities, "
            "%d must_cite, %d anti_detection_rules, %d sections",
            genre,
            len(keywords),
            len(semantic_kws),
            len(base_constraints["must_mention_entities"]),
            len(source_grounding["must_cite"]),
            len(anti_detection_rules),
            len(structural_scaffolding),
        )

        return AdapterOutput(
            domain=self.get_domain(),
            constraints=constraints,
            prompt_variables=prompt_variables,
            metadata=metadata,
            warnings=warnings,
        )

    def validate_result(self, result: PipelineResult) -> list[str]:
        """Extend base validation with genre-specific checks."""
        issues = super().validate_result(result)
        n = len(result.keywords or [])

        if n < 3:
            issues.append(
                f"Only {n} keyword(s) — genre_conventions and source_grounding "
                "will have limited coverage"
            )

        if self.genre == "long-form-essay" and n < 8:
            issues.append(
                "Long-form essay with fewer than 8 keywords: structural_scaffolding "
                "will have sparse keyword clusters"
            )

        return issues

    def render_prompt(self, output: AdapterOutput) -> str | None:
        """
        Render the genre-specific prompt template.

        Falls back to output.to_prompt_context() if no template file is found.
        """
        rendered = super().render_prompt(output)
        if rendered is not None:
            return rendered

        logger.warning(
            "WriterAdapter[%s]: no template at %s — using fallback context block",
            self.genre,
            self.get_prompt_template_path(),
        )
        return output.to_prompt_context()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_source_grounding(self, keywords: list[Keyword]) -> dict[str, list[str]]:
        """
        Split citation-worthy keywords into must_cite and verify_before_publish.

        must_cite: Keywords of type STAT/CLAIM/FINDING/STUDY with confidence >= 0.60.
            These represent statistical claims, research findings, or attributed
            statements that REQUIRE a verifiable source URL before publication.
            Hallucinated statistics are the primary AI-detection signal used by
            fact-checkers.

        verify_before_publish: Keywords of type ORG/PRODUCT/PERSON with confidence
            >= entity_threshold. These came from the input text (grounded) but
            may contain errors if the input itself was unverified. Should be
            checked against primary sources before the content ships.
        """
        must_cite: list[str] = []
        verify: list[str] = []
        seen: set[str] = set()

        for kw in sorted(keywords, key=lambda k: k.score, reverse=True):
            if kw.score < _CITATION_THRESHOLD or kw.text in seen:
                continue
            seen.add(kw.text)

            if kw.type in _MUST_CITE_TYPES and kw.confidence >= 0.60:
                must_cite.append(kw.text)
            elif kw.type in _VERIFY_TYPES and kw.confidence >= self._entity_threshold:
                verify.append(kw.text)
            elif kw.type in _CITATION_TYPES and kw.confidence >= 0.50:
                # Fallback: other citation-worthy types go to verify
                if kw.text not in must_cite:
                    verify.append(kw.text)

        return {
            "must_cite": must_cite[:10],
            "verify_before_publish": verify[:10],
        }

    def _build_keyword_clusters(
        self, keywords: list[Keyword], genre: str
    ) -> list[list[str]]:
        """
        Distribute keywords into genre-appropriate section buckets.

        Returns a list of lists where each inner list is the keyword texts
        recommended for the corresponding scaffold section.
        """
        target_sections = {
            "guest-post": 6,
            "long-form-essay": 5,
            "product-announcement": 4,
            "general": 5,
        }.get(genre, 5)

        if not keywords:
            return [[] for _ in range(target_sections)]

        sorted_kws = sorted(keywords, key=lambda k: k.score, reverse=True)

        # Distribute round-robin with priority ordering by type
        by_type: dict[str, list[str]] = defaultdict(list)
        for kw in sorted_kws:
            by_type[kw.type].append(kw.text)

        priority_order = [
            "ORG", "PERSON", "PRODUCT", "CONCEPT", "TECHNOLOGY",
            "FIELD", "METHOD", "TOOL", "STAT", "FINDING", "CLAIM",
        ]
        flat: list[str] = []
        for t in priority_order:
            flat.extend(by_type.pop(t, []))
        for remaining in by_type.values():
            flat.extend(remaining)

        clusters: list[list[str]] = [[] for _ in range(target_sections)]
        for i, text in enumerate(flat):
            clusters[i % target_sections].append(text)

        return clusters

    def _build_scaffolding(
        self, genre: str, clusters: list[list[str]]
    ) -> list[dict[str, Any]]:
        """Call the genre-specific scaffold builder."""
        builders = {
            "guest-post":           _make_guest_post_scaffold,
            "long-form-essay":      _make_essay_scaffold,
            "product-announcement": _make_announcement_scaffold,
            "general":              _make_general_scaffold,
        }
        return builders.get(genre, _make_general_scaffold)(clusters)

    def _build_genre_length(self, genre: str, context: dict) -> dict[str, int]:
        """Return genre-calibrated length guidance with optional context override."""
        if "word_count" in context:
            t = int(context["word_count"])
            return {"target": t, "min": max(200, int(t * 0.8)), "max": int(t * 1.3)}
        return dict(_GENRE_LENGTH.get(genre, _GENRE_LENGTH["general"]))

    def __repr__(self) -> str:
        return f"WriterAdapter(genre={self.genre!r})"


# ---------------------------------------------------------------------------
# Registration — all 4 keys
# ---------------------------------------------------------------------------

AdapterRegistry.register("writer-general", WriterAdapter)

def _factory_guest_post() -> WriterAdapter:
    return WriterAdapter("guest-post")

def _factory_essay() -> WriterAdapter:
    return WriterAdapter("long-form-essay")

def _factory_announcement() -> WriterAdapter:
    return WriterAdapter("product-announcement")

AdapterRegistry.register("writer-guest-post", _factory_guest_post)
AdapterRegistry.register("writer-long-form-essay", _factory_essay)
AdapterRegistry.register("writer-product-announcement", _factory_announcement)

logger.debug(
    "WriterAdapter: registered domains: %s",
    ["writer-general", "writer-guest-post", "writer-long-form-essay", "writer-product-announcement"],
)
