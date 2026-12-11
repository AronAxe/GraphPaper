# Changelog

## 0.14.0 — Writing from the graph

Find article angles in a layered graph, combine notes from multiple branches and sources, and see their assignments in the outline. Review clearer note titles and descriptions beside their original passages. [Release details](docs/RELEASE-0.14.0.md).

## 0.13.0 - From the topic tree to an article

- Expand topics and notes in a stable tree, with optional author-supplied topic names.
- Start a draft from a specific topic, idea or source. Choose the article's direction, review its outline, then write and export it.
- Explain existing link paths in text. Keep link inspection and editing separate from the writing workflow.
- Show a published description, saved abstract or clean contiguous excerpt instead of flattened web navigation.

[Release details](docs/RELEASE-0.13.0.md).

## 0.12.1 — Put the material on the first screen

- Compact the Map header so topic cards are visible on shorter desktop displays.
- Keep the article title and short thesis in view, with the complete writing direction available in a disclosure.
- Check the first topic's position and readable content at a 675-pixel viewport height in the shared browser workflow.
- Wait for project changes before entering Connections in the asynchronous regression checks.

[Release details](docs/RELEASE-0.12.1.md).

## 0.12.0 — Expandable research map

- Open the Graph tab in a structured topic overview, with bounded layers instead of an immediate canvas of individual nodes.
- Expand groups, follow breadcrumbs, and read full idea titles and saved descriptions before exploring relationships.
- Browse Articles & sources with full scholarly titles, author details, saved abstracts or explicitly labelled source excerpts, and linked ideas.
- Keep whole-project search available from every map layer; navigation does not change sources, graph content or the manuscript.
- Make the 2D/3D Connections view an explicit choice, including a view of the current group's connections; preserve manual layouts and graph editing.
- Exercise the new default using a dense synthetic research project in the browser, compiled Windows application and freshly extracted download.

[Release details](docs/RELEASE-0.12.0.md).

## 0.11.2 — Visible connections and graph depth

- Keep a selected idea's neighbours and actual connections in the overview before filling its display budget with unrelated nodes.
- Fit a God node and its displayed neighbourhood together, and distinguish displayed connections from the full saved count.
- Keep ordinary and unselected connections readable while emphasizing the selected idea.
- Arrange the 3D graph through a volume using relationships in all three dimensions, with a separate flat 2D view.
- Verify a 34-neighbour hub's rendered lines and endpoints in the browser and compiled Windows app.

[Release details](docs/RELEASE-0.11.2.md).

## 0.11.1 — Model refresh and writing feedback

- Update the bundled Codex runtime and make explicit model refresh discard only GraphPaper’s model metadata cache before reloading the catalogue. Account credentials remain managed by Codex.
- Preserve selected models while refreshing, display provider model names, and restore model suggestions when reopening Connections.
- Let Graphify pass an explicit Codex model ID through with provider-default reasoning even when an older catalogue lacks it; retain capability checks for explicit reasoning overrides.
- Record normal author angle selections as local System One preferences and recover compatible selections from existing projects.
- Reuse bounded actual preference examples and corrections in later writing within the same saved voice and mode, without treating them as source evidence.
- Show recorded feedback separately from the evidence required to activate the optional local ranker; retain its validation and fidelity gates.

[Release details](docs/RELEASE-0.11.1.md).

## 0.11.0 — Continue an existing article

- Import Word DOC/DOCX, Markdown and text-based PDF manuscripts directly into the writing editor, with original files, draft checkpoints and an outline retained locally.
- Detect existing bibliographies, numbered and author-year citations, DOI/PMID/arXiv identifiers, Markdown links and notes. Resolve real records automatically and keep ambiguous, missing and unavailable lookups inspectable.
- Connect manuscripts, sections and deduplicated cited sources in the editable graph. Optionally retrieve accessible full text and extract ideas with the configured model in the same import action.
- Preserve existing citation wording, author-uploaded evidence, source exclusions, edits and optimistic revisions. Partial reference batches survive cancellation.
- Add import controls on the welcome screen, Sources and Write, reference review and manual linking, package support for legacy Word files, and regression/browser workflow coverage.

[Release details](docs/RELEASE-0.11.0.md).

## 0.10.0 — source discovery in every project

- Added a visible Find sources desk with OpenAlex, PubMed, Semantic Scholar, arXiv, Crossref and Europe PMC, topic/date/access controls, previews and direct selected-paper import.
- Added OpenAlex meaning search and JEV relevance/coverage decisions with one bounded optional follow-up; ordinary search makes no model calls. Optional query generation remains separately reviewable.
- Preserved provider provenance, author screening, existing source text and writing briefs across repeated searches. Improved deduplication, optional API keys, rate limits, query syntax, partial failures and request-key redaction.
- Exposed shared discovery to MCP agents, retained Science manuscript tools, and updated the README/wiki and release validation.

[Release details](docs/RELEASE-0.10.0.md).


## 0.9.0 — God nodes and gray paper

- Add a ranked God nodes panel and graph highlights. Jump directly to a hub and its immediate neighborhood, with unsaved graph edits guarded.
- Rank the entire saved graph by distinct connected ideas, retaining writing concepts and excluding duplicate/reverse links, self-links, dangling endpoints and isolates from the count. Refresh after graph changes without extraction or model calls.
- Expose the same read-only hub ranking through the local API, MCP adapter and agent guides.
- Neutralize the sidebar’s orange paper cast with cool gray surfaces, keeping the real scanned grid and adding subtle pencil and eraser marks.
- Update the bundled official Graphify runtime from 0.9.80 to 0.9.125. Align its Python range, verify PyYAML readiness, and require the complete Apache/MIT/NOTICE license bundle.
- Extend actual upstream-process, API, MCP, browser and native release checks for the updated runtime and hub controls.

## 0.8.1 — Humanizer v4

- Adapt all 26 contextual writing patterns from blader/humanizer v4.0.0, pinned to revision `a32f24407364c74c812b43c15926d638bee1e072`.
- Audit Humanize's first rewrite against the complete original, then make one final rewrite when actionable patterns or fidelity issues remain. Keep Deslop's focused single-pass flow.
- Show bounded first-rewrite inspection notes, completed stages, and reported section coverage beside the reversible proposal. Keep the final meaning/stance/voice assessment separate.
- Preserve the author’s current direction, saved voice, deliberate rhetoric, informal register, anger, and meaningful qualifications. Prohibit invented facts and experiences.
- Accept valid short unchanged prose, retain full Markdown code spans, and reject malformed or incomplete audits without replacing existing work.
- Preflight impossible full-text audits against the configured context budget, retain per-call accounting and cancellation, and include upstream licensing in source, Python, and Windows distributions.

## 0.8.0 — Agent access and cited exports

- Connect local AI agents to the desktop or headless workspace through the GraphPaper MCP adapter.
- Let agents inspect sources and graphs, apply voices, edit drafts, run writing jobs, and export files. If a draft changes in another session, the writing desk lets you compare and merge the two versions.
- Show numbered citations and a matching reference list in Nonfiction and Polemic previews. Flag unresolved references before export.
- Save a PDF or editable Word manuscript directly from the writing desk, with the cited sources included.
- Ship the MCP adapter and its setup guide in the Windows ZIP.

## 0.7.1 — Downloaded Windows runtime fix

- Detect Internet-blocked bundled window DLLs before Python.NET initialization.
- Verify per-build DLL hashes; ask native consent for narrowly scoped unblocking.
- Replace blanket WebView2 advice with error-specific diagnostics.
- Gate releases on fresh ZIP extraction and native consent/marked-DLL regression, including existing System One, graph and writing workflows.


## 0.6.0

- Replace the green wash with ink-blue/charcoal surfaces and a licensed scan of real graph paper in the sidebar.
- Add spatial XYZ/SVG graph navigation, 2D switching, focus/filter/display budgets, adaptive labels and distinct directed relationship styles.
- Add persistent manual node/edge editing, creation, connection, confirmed deletion and graph-only undo without rewriting manuscripts or losing provenance.
- Add synthetic dense-graph browser checks, geometry tests and native compiled graph-editor release checks.


## 0.5.0

- Bound and automatically batch JEV requests by actual serialized UTF-8 size; remove voice-training prose from decision payloads.
- Add named, reusable voice graphs with independent training, graph editing, import/export and explicit application across projects.
- Compose namespaced style/evidence overlays without altering the research graph; current author instructions override saved style preferences.
- Keep unrepresentable optional decisions honestly unscored instead of aborting completed writing.
- Implement and validate the update using GitHub-hosted runners only.


## 0.4.0

- Add Polemic and a reversible writing-mode switch for existing projects.
- Separate thesis, writing purpose, rhetorical force and evidence detail; remove unconditional neutrality/counterargument pressure.
- Supply author voice and intention to angle selection, JEV scoring, outlining, review, revision and prose polishing.
- Draft short argumentative pieces as coherent wholes rather than restarting the same disclaimers for each section.
- Track stale angle/outline/review context; refresh angles without rebuilding the graph; flag stance drift as a meaning change.
- Preserve source checks, native Windows fixes, Graphify/Codex, Science/APA, project folders and existing manuscripts.


## 0.3.1

- Repair external Graphify extraction with the configured provider, including official Codex OAuth and extraction-role reasoning.
- Bundle pinned public Graphify 0.9.80, SDKs, metadata, tokenizer cache and licences in Windows builds; publish explicit source requirements.
- Route job-scoped inference through an authenticated loopback adapter, with shared accounting, no API fallback and no duplicate Native extraction.
- Preserve source-file provenance into graph inspection and angle retrieval; reject malformed/partial graph results.
- Add runtime diagnostics, deadline/cancellation coverage, compatibility tests, actual external-worker tests and compiled-native release gates.


## 0.3.0

- Provider-native, model-aware reasoning effort for writer/editor/extraction roles, with Codex catalog support and explicit thinking budgets.
- Third Science workspace with real scholarly database searches, documented screening, open full text, evidence appraisal and scientific drafting.
- APA 7 professional manuscripts, metadata-based references, research-package export and manuscript-specific author confirmation.
- Retained the 0.2.1 private native bridge and nonblocking save-on-close fix; added native Science regression coverage.
- Rendered export inspection fixed empty-page overflow and inherited heading-theme fonts.


## 0.2.1 ? 2026-10-06

- Fix recursive native-window exposure in the JavaScript bridge.
- Fix native close/save deadlock without discarding pending edits.
- Add real Windows mouse, bridge, dialog and save-on-close regression tests for the compiled release.

## 0.2.0 — 2026-10-05

- Learn and edit an author voice from uploaded writing or selected article URLs.
- Separate project folders, stable-file automatic Inbox imports, role subfolders and original uploads.
- Local prose inspection, humanizer/deslopping proposals, protected factual spans and explicit accept/reject with version history.
- Official Codex browser OAuth and subscription-based writing, with an isolated account directory and bundled Windows runtime.
- Dedicated new workflow, API, subprocess and browser tests; versioned Windows release packaging with SHA-256 provenance.


## 0.1.0 — 2026-10-05

Initial GraphPaper writing studio:

- Native Windows-oriented desktop shell, graphical source-edition setup, dark/light interface and responsive browser layout.
- Document/text/URL import, explicit evidence/canon/inspiration/voice roles, cached quote-anchored extraction and Graphify JSON/optional CLI integration.
- Interactive graph, path inspection, pin/exclude controls and typed motif-based angle discovery.
- OpenRouter-preferred JEV, direct TypeSafe route, explicit choices, evidence-gap signals and bounded revision gate.
- Independent nonfiction and fiction generation; editable outlines; scene-level continuity ledger.
- Local autosave, optimistic concurrency, draft checkpoints, versions, reviews and Word/Markdown/HTML/JSON export.
- Secure key storage, cloud opt-in, local API protections, provider request accounting and cancellation.
- Initial local validation: 86 passing unit/integration tests, 17 passing browser workflow checks and a loopback asset self-test. Live providers and interactive native Windows UI require separate validation.
- Windows CI/package workflows and an optional separate graphical branch publisher.
