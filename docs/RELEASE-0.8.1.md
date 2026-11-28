# GraphPaper 0.8.1 — Humanizer v4

Humanize now follows the fuller editing method from [blader/humanizer v4.0.0](https://github.com/blader/humanizer/blob/a32f24407364c74c812b43c15926d638bee1e072/SKILL.md), with GraphPaper's factual and authorial safeguards.

## What changes

- The editor considers all 26 patterns, including empty contrasts, staged openings, repetitive closers, forced triads, generic emphasis, decorative formatting, chatbot residue, and background written for the wrong reader.
- Humanize and the combined editing option first rewrite the complete manuscript, inspect that rewrite against the original, and make one final revision when needed. A separate System One or contextual-editor check then compares the final proposal with the original.
- **Compare proposed edit** now shows the method, completed stages, reported section coverage, and bounded inspection notes. The notes describe the first rewrite; they do not certify the final version.
- Deslop retains its quicker focused pass and independent fidelity check. **Inspect prose** remains a free local heuristic scan, with no model calls.

## Your voice and manuscript stay under your control

The current author instruction overrides saved habits, and the supplied voice overrides generic style preferences. The editor preserves deliberate repetition, useful contrasts, scientific uncertainty, strong opinions, humor, and anger. Informal writing can remain unchanged. It must not invent facts, sources, personal experiences, or fictional events to make prose seem more specific.

Quotations, numbers, citation markers, links, and code receive protection checks at each rewrite. This update also handles longer Markdown fences, shorter fences inside them, unclosed fences, indented code, and multi-backtick inline code. Valid short text is no longer rejected merely for being under twenty characters.

The original remains the current manuscript until acceptance. Invalid audits, missing section coverage, cancelled jobs, exceeded budgets, and invalid rewrites leave the original and previous proposal intact. Accepted edits retain the previous draft in Versions.

## Cost, coverage, and validation scope

Humanize adds a model inspection request and, when needed, one final rewrite request. Existing request limits, usage receipts, context limits, and cancellation apply. If even the shortest permissible rewrite cannot fit the mandatory full-original audit, GraphPaper stops before sending an editing request. It never silently clips the manuscript to claim a complete review.

Automated tests use controlled provider responses to exercise the pipeline, protected content, full-context checks, cancellation, persistence, and the comparison interface. They do not establish live-model writing quality or detector performance. Editorial assessments remain fallible; inspect consequential changes before acceptance.

The agent skill and MCP access use the same backend. [Humanize guide](VOICE-AND-PROSE.md) · [Agent setup](AGENT-MCP.md) · [Third-party attribution and MIT license](../THIRD-PARTY-NOTICES.md)
