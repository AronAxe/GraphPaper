# GraphPaper 0.11.0 — Continue your existing article

Choose **Import article** on the welcome screen, in **Sources**, or in **Write** to bring an article you are already writing into GraphPaper.

## Manuscripts and their cited sources

- Load Word `.doc` / `.docx`, Markdown `.md` / `.markdown`, or PDF into an editable manuscript.
- Retain the original file and a draft checkpoint. Replacing an existing draft requires an explicit selection and keeps the previous text in Versions.
- Detect references from bibliographies, author–year and numbered citations, DOI/PMID/PMC/arXiv identifiers, links and Markdown notes or citation keys.
- Look up actual bibliographic records through the existing scholarly connections. Reuse matching sources, show uncertain candidates, and distinguish missing references from temporarily unavailable providers.
- Retrieve cited public web pages and optionally try accessible full-text copies of matched papers. Source records distinguish metadata, abstracts, full text and author-supplied content.
- Connect the manuscript, its sections and cited works in the graph immediately. Select **Extract ideas and claims** to also run the existing configured extraction model, with the normal permissions and usage budget.

## Keep working from where you left off

The article's wording and original citation syntax remain in the editor. The lookup record and citation graph supply links to the sources separately, and the editorial workflow can read those mappings. A matched reference identifies a work; it does not certify that the work supports every claim.

**Review citations** shows matches, possible alternatives, unavailable lookups and unresolved entries. Choose the intended work, link an existing evidence source, retry a lookup, or skip a detected reference. Citation lookup and review preserve author-uploaded text, screening exclusions, graph edits and newer draft revisions. Optional idea extraction rebuilds the graph using the configured graph engine.

Import and reference lookup make no model calls. Semantic idea extraction is an optional model action. Reference lookup contacts research services with citation details and may visit public links in the manuscript. Keep lookup deselected for a local-only import.

## Format and lookup limits

The file limit is 20 MB and the draft limit is one million characters. DOCX conversion preserves common headings, paragraphs, lists, tables, links and note text; legacy DOC uses a bundled Word 97–2003 text parser. This does not reproduce every Word layout, figure, equation or revision feature. PDF import requires embedded text; scanned PDFs need OCR first. Encrypted or unsupported documents fail with a specific explanation.

Up to 500 detected references are tracked, subject to the existing project source limits. Incomplete author–year mentions and citation keys without an accompanying reference may remain unresolved. The original article remains editable even when a provider fails or a source cannot be identified.

## Validation and delivery

New tests cover actual DOCX/PDF extraction, binary Word containers, citation offsets and matching, duplicate records, source scope, manuscript preservation, ambiguous selection, optimistic version conflicts, graph continuity and recoverable lookup batches. The browser workflow exercises the real local app with clearly labelled synthetic source records; it makes no paid model calls or live database requests.

The Windows ZIP follows the existing regression, browser, compiled-window and fresh-download validation gates. Each published release links the build run and checksum for its actual archive. Local or synthetic checks do not claim live availability or scientific accuracy for every provider.

Read the [article import guide](https://github.com/AronAxe/GraphPaper/wiki/Import-an-Existing-Article) for the full workflow. To upgrade, close GraphPaper, extract the complete Windows ZIP and keep `_internal` beside `GraphPaper.exe`. Existing projects remain in their normal local data directory.
