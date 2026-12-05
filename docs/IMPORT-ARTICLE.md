# Continue an existing article

Use **Import article** when you already have a draft and want to keep working on it in GraphPaper. The text becomes your editable manuscript, the article’s structure is added to the graph, and GraphPaper can look up the sources it already cites.

This is available from the welcome screen, **Sources**, and **Write**. Ordinary source upload remains available for documents you want to use as research material.

## Import your draft

1. Select **Import article** and choose a **Word document (`.doc` or `.docx`)**, **Markdown file (`.md` or `.markdown`)**, or **PDF**. You can also drop the file into the import dialog. The limit is 20 MB.
2. Choose a new project or the project you have open. For a new project, enter a title and select the writing mode.
3. If the current project already contains a draft, explicitly choose to replace it. The previous text remains in **Versions**.
4. Leave **Find the sources already cited** selected to run source lookup after import. Select **Retrieve available full text** to also try accessible copies of matched papers. **Extract ideas and claims** builds the full knowledge graph using your configured model and normal request budget; it starts selected when a model and the required processing permission are already configured.
5. Select **Import article**. The draft opens in **Write**, with a progress bar for the source lookup. The manuscript and its initial graph are saved before lookup begins.

Importing and reference lookup do not require a writing-model connection or make AI calls. Lookup sends citation details to scholarly services and may fetch public URLs already cited by the article. You can clear the lookup checkbox to import locally and start lookup later.

## What comes across

The article’s text becomes an editable Markdown draft. The original upload is retained with the project, and the imported text remains available as a source of manuscript provenance. It is not automatically treated as independent evidence for its own claims.

Word documents are converted into readable text and Markdown structure. This is not a layout-preserving Word editor: complex formatting, figures, comments and revision history may need manual handling. Read the import notes for the selected file. Legacy `.doc` support applies to readable supported Word binary documents; encrypted or unsupported files produce a specific error instead of guessed text.

Markdown keeps the author’s text and markup. Citation discovery can use bibliography entries, links, reference definitions and recognizable inline citation markers; a citation key alone may not contain enough information to identify a work.

PDF import uses embedded text. Review reading order, columns, tables and line breaks after import. An image-only or scanned PDF needs OCR before GraphPaper can import its text. Encrypted PDFs must be unlocked first.

The initial graph connects the article, its sections and detected citations. **Extract ideas and claims** can then run the normal model-assisted extraction automatically as part of the import, using the configured graph engine and existing model permissions. You can also run **Build knowledge graph** later. A citation connection records that the article mentions a source; it does not assert that the source proves the article’s claim.

## Review the sources GraphPaper finds

Select **Review citations** from the imported-article card in **Sources** or **Write**, or from the graph. The review shows the original reference text alongside lookup status:

| Status | Meaning |
|---|---|
| **Matched** | A retrieved source met the automatic matching criteria. Read its text before relying on its findings. |
| **Choose a match** | There are plausible candidates, but GraphPaper did not select one automatically. |
| **Not found** | Completed lookups did not identify a sufficiently convincing source. |
| **Lookup unavailable** | A service could not complete its lookup, for example because of a temporary error or rate limit. |
| **Waiting for lookup** | The reference has not yet been resolved. |
| **Selected by you** | You chose a candidate or linked an existing project source. |
| **Skipped** | You chose to leave this reference out of lookup. Its original text is retained. |

Filter the list to **Need attention**, search by title, author or DOI, and open **Review reference** for an individual entry. You can:

- Inspect candidates and select **Use this match** for the correct work.
- Read the retrieved source or open its public record.
- Link a reference to an enabled evidence source already in the project.
- Retry a failed lookup or skip a reference that is not useful to resolve.

Use **Look up references** to run another lookup. The review remains part of the saved project, and confirmed links are reused rather than creating duplicate source nodes on every run.

## Abstracts, complete papers and missing references

Some services return a full paper, some supply an abstract, and some provide only bibliographic details. The source record keeps that distinction visible. Finding a title and DOI does not mean GraphPaper has read the paper.

If an accessible full-text copy is unavailable, you can obtain a copy you are entitled to use, upload it through **Sources**, and link the existing citation to that source. Uncertain author–year mentions, incomplete references and unresolved citation keys remain visible for correction; they do not prevent you from editing the imported draft.

The imported article’s original wording and citation text remain editable. Source matching and its graph links are recorded separately. Review the manuscript’s existing reference list when you later add new citations or change export formatting.

See also [Projects and sources](PROJECTS-AND-SOURCES.md), [Find sources](SOURCE-DISCOVERY.md), [Graph controls](GRAPH-STUDIO.md), and [Exports](EXPORTS-AND-APA.md).
