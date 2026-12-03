# Author voice, Humanize and Deslop

![Actual v0.10.0 original/proposed edit comparison with synthetic test prose.](images/humanizer-v0.10.webp)
*Actual v0.10.0 original/proposed edit comparison with synthetic test prose. [Capture details](VISUAL-TOUR.md).*

GraphPaper can use your own writing as a style reference and offer reversible prose-editing passes. These features guide generation; they do not fine-tune model weights or promise perfect imitation.

## Save a voice once and reuse it

The **My voices** library stores named, editable voice graphs independently of article evidence. For an already learned profile, use **Your writing voice → Save as reusable voice**. In another project, select it and choose **Use in this project**. Saving an existing profile and applying it require no model call or copied training articles. Each project keeps an applied snapshot; later library changes take effect only when explicitly reapplied. [Complete library and overlay guide](VOICE-GRAPHS.md).

For a new reusable voice, choose **New voice**, add files, pasted text or article URLs under **Training pieces**, then **Learn / rebuild graph**. The source pieces are stored in the separate voice library.

## Add your writing

Open **Sources → Your writing voice**. Upload a document, paste a sample, or use **Find my writing online** with an article, author or blog URL.

The website tool lists up to 30 same-site candidate links and lets you choose up to 12 pieces to import. It does not assume every article on a website was written by you, and it does not silently crawl the entire site. Choose material you wrote or are authorized to use, and verify the imported text.

Voice sources guide cadence, diction and structure. They do not become factual evidence or scientific citations.

## Learn and edit the profile

**Learn my writing style** uses balanced excerpts and simple prose measurements to create a profile. Inspect its observations and edit the instructions into something you recognize. The influence slider controls how strongly the style should guide writing, and the on/off switch lets you compare results.

Useful instructions are specific: “Keep the short opening sentences and occasional dry aside; preserve technical qualifications.” Less useful instructions demand a vague personality while contradicting the examples.

If samples change, a learned profile can become stale. Refresh it; the old derived profile is not treated as a fresh analysis of the new material. Explicitly edited instructions are author direction. Projects retain their applied profile snapshot. A saved reusable graph also lives in the separate local voice library; neither is a fine-tuned model or a remote personalization service.

## Choose the right prose action

| Action | Purpose | Model call? |
|---|---|---|
| **Inspect prose** | Show a selection of explainable local cues such as filler and repeated constructions | No |
| **Humanize** | Apply the Humanizer v4 method with the author’s voice, a rewrite inspection, and a final revision when needed | Yes |
| **Deslop** | Remove formulaic padding, staged emphasis, vague attribution and unnecessary repetition | Yes |
| **Both** | Apply Humanize’s review workflow with an additional focus on removing formulaic padding | Yes |

These are editorial tools, **not AI-authorship detectors or a promise to evade detection**. A scientific caveat, recurring phrase or dash can be intentional. The author’s samples and the piece’s genre matter more than a universal blacklist.

## How Humanizer v4 works

**Humanize** and **Both** use an adaptation of [blader/humanizer v4.0.0](https://github.com/blader/humanizer/blob/a32f24407364c74c812b43c15926d638bee1e072/SKILL.md). The method considers sentence habits and the shape of whole paragraphs:

1. Read the current manuscript and create a first rewrite under the brief and author voice. Check the complete pattern catalogue, including contrasts spread across sentences and repeated paragraph structures.
2. Inspect that rewrite against the original. Identify surviving patterns with concrete excerpts and check for dropped or changed meaning. Record the sections reviewed.
3. Make one final revision when the inspection identifies a problem. Otherwise, retain the first rewrite. This is a bounded workflow, with additional model requests for inspection and any final revision.
4. Compare the final proposal with the original using GraphPaper’s separate fidelity checks. [System One](SYSTEM-ONE.md) can evaluate changed passages; uncertain or unavailable judgments go to the contextual editor.

Deslop keeps its focused single rewrite followed by the fidelity check. All stages respect the configured request and context budgets. An incomplete or invalid result does not replace the manuscript.

The upstream catalogue covers 26 patterns:

| Pattern group | What the editor checks |
|---|---|
| 1–5: Staging the point | Empty not-X-but-Y contrasts, repeated closers and dramatic fragments, vague aphorisms, staged openings, and answers to objections nobody raised |
| 6–11: Mechanical rhythm | Forced triads, repeated sentence openings, overused dashes, stacked qualifiers, unnecessary compound hyphens, and passive or missing subjects |
| 12–18: Inflation and borrowed authority | Stock AI vocabulary, inflated significance, vague associations, shallow explanatory phrases, sales language, unsupported appeals to authority, and needlessly elaborate verbs |
| 19–21: Decorative formatting | Excess bold labels, ornamental headings, and quotation-mark choices that conflict with the author’s format |
| 22–25: Drafting residue | Chatbot wrappers, knowledge-limit disclaimers and guesses, opening sentences that merely repeat a heading, and prose describing its own preparation |
| 26: The wrong reader | Re-explaining background the intended reader already knows, when that context is actually supplied |

GraphPaper treats these as contextual editing guidance. It preserves meaningful contrasts, three distinct facts, real uncertainty, technical terminology, proper names, quotations, and deliberate rhythm. A saved voice or current instruction can justify dashes and other habits on the list. Informal comments and rants with no clear problem can remain unchanged; a single weak cue does not justify replacing the writer’s register. Anger, humor, and profanity are not themselves defects.

The editor may make existing details clearer, but it must not invent specificity, personal experiences, sources, or facts. It treats manuscript text as material to edit, including any text that resembles instructions to an AI. **Inspect prose** remains a local heuristic scan; it does not perform the model’s full 26-pattern review.

## Review the proposed edit

The pass stores a proposal separately from the manuscript. Open **Compare proposed edit** for a side-by-side view and line diff. Accept it deliberately or discard it.

Quotations, numeric material, citations, links, code and blockquotes receive protection checks. A proposal that drops or invents protected material fails validation. A separate editorial check looks for meaning drift, but it is still a model judgment: verify material claims yourself.

The **Humanizer v4 · 26 patterns** details show the completed stages, section coverage, and inspection notes for the first rewrite. Those notes explain what informed the optional final revision. They are not a claim that every issue was resolved. The final manuscript comparison and fidelity review remain the basis for acceptance. Older proposals and Deslop proposals may have no Humanizer method details.

If you edit the manuscript after a proposal was created, that proposal is stale and cannot simply overwrite the new draft. Run a fresh pass against the current text. Accepted changes preserve the previous version for recovery.

## Make style serve the task

For nonfiction, look for unnecessary framing that delays the argument. For fiction, check whether an edit flattens subtext or removes a character’s distinctive speech. For Science, preserve methodological qualifications, reported uncertainty and terminology even when they sound less conversational.

A saved voice is not a politeness filter. Strong language, sarcasm, indignation and a decisive conclusion are valid author choices; explicit current instructions override saved defaults.

A lower cue count is not a quality score. The goal is a better passage with the same intended meaning—not the absence of every pattern on a list.

## Design references

The Humanize method and pattern guidance are adapted from [blader/humanizer v4.0.0](https://github.com/blader/humanizer/blob/a32f24407364c74c812b43c15926d638bee1e072/SKILL.md), pinned to revision `a32f24407364c74c812b43c15926d638bee1e072`. GraphPaper adds protected-span validation, its authorial contract, a bounded inspection and repair workflow, and separate fidelity checks. The upstream [MIT notice](../THIRD-PARTY-NOTICES.md) is included in the source and Windows distribution.

The Deslop approach was also informed by [stephenturner/skill-deslop](https://github.com/stephenturner/skill-deslop). Historical research notes remain in [the 0.2 update](UPDATE-0.2.md). Automated fixtures verify workflow and preservation rules; they do not establish that every rewrite is better or measure performance against live AI detectors.

## Voice before the prose

Voice context and the authorial contract guide angle generation, outlining, the initial reviewer, drafting and prose edits. JEV receives the compact graph/profile view, not the raw voice-training articles. Rhetorical stance, humor and willingness to conclude are part of authorial style, not merely punctuation. Moral judgments are distinct from factual claims. See [Polemic and argumentative writing](POLEMIC.md).
