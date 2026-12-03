# GraphPaper 0.10.0 — Find sources in your writing studio

Search research databases directly from **Sources → Find sources** in every project. Inspect papers and add selected abstracts or metadata straight to your source library, with citation identifiers and provenance. Uploads, project folders, pasted text and URLs remain available.

## Source discovery

- Added **OpenAlex**, including keyword and meaning-based retrieval, alongside PubMed, Semantic Scholar, arXiv, Crossref and Europe PMC.
- Exposed topic search, database choices, dates, result limits, preprints and confirmed open-access filters directly in the workspace.
- Added single-paper and bulk **Add to sources**, abstract previews, imported-source links, latest-search/all-papers views and visible provider failures.
- Retained the Science protocol, screening decisions, evidence appraisal and APA manuscript workflow.
- Preserved existing writing briefs, uploaded/full-text source content and prior inclusion decisions when searching again.

## JEV and optional query planning

- **Search databases** makes no AI calls and requires no writing-model connection.
- **Smart search** uses JEV to assess actual retrieved records for relevance, useful evidence, perspective and missing full-text detail.
- A confidence-gated decision can request one additional OpenAlex meaning search for the original topic. Explicit query plans, provider choices and search modes remain authoritative.
- Provider results are interleaved before the bounded JEV shortlist. Unassessed and contrary findings remain accessible, and relevance is not labelled as scientific validity.
- **Plan search queries** is a separate optional generative step. Proposed terms are editable and do not execute a search.
- Decisions use the existing typed validation, request budgets, exact-context cache and visible System One receipts. Unavailable JEV assessments leave usable database results intact.

## Provider correctness and provenance

- Corrected Semantic Scholar year-range syntax and plain-text query handling.
- Updated Crossref public request pacing and preserved Boolean/date grouping for PubMed and Europe PMC.
- Added bounded OpenAlex abstract reconstruction, optional protected API-key storage, incomplete-response warnings and safer record parsing.
- Improved persistent-identifier deduplication, retraction visibility, source limits and stale-graph notices after full-text retrieval.
- Cached successful exact searches for 15 minutes and retained reproducible queries, caps, transformations and failure details without credentials.

## Agent access and documentation

MCP now supports saved discovery inspection, search configuration and selected-paper import. The generic `source-*` jobs expose basic search, Smart search, query planning, ranking and open full text. Read-only clients cannot start those actions.

The README and wiki include the new [source discovery guide](https://github.com/AronAxe/GraphPaper/wiki/Find-Sources), workflow instructions and application captures. Release publication follows the existing source, browser, compiled Windows and fresh ZIP validation gates. Live database checks use public test topics and no model keys; synthetic model fixtures verify behavior without claiming scientific assessment accuracy.

## Upgrade

Close GraphPaper, extract the complete Windows ZIP and keep `_internal` next to `GraphPaper.exe`. Existing projects stay in their local data directory. No source re-upload or graph rebuild is needed merely to upgrade. Add newly discovered sources when you want them, then rebuild the graph to incorporate the new material.
