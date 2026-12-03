# Find sources inside GraphPaper

**Find sources** is available in every project. Search a topic, inspect the returned papers, and add selected results directly to your source library. Your uploads, project Inbox, pasted text and URL imports remain available alongside it.

## Search and add a paper

1. Open a project and choose **Sources → Find sources**, or use **Find sources** in the sidebar. Science projects open their Research desk directly.
2. Enter a topic or research question. Choose the databases, then select **Search databases**. This action uses no writing model and makes no JEV calls.
3. Read the result cards and select **Inspect paper** for the retrieved abstract, reference details and access scope. The original database record remains linked.
4. Choose **Add to sources** on a paper, or select several and add them together. Science also offers **Include selected** with a recorded screening reason. The retrieved abstract or metadata becomes a source immediately, with its own `S#` citation identifier. No download-and-upload round trip is needed.
5. Use **Read imported text** to inspect what was added. **Fetch open full text** tries available open copies for included papers. If no complete text is accessible, the abstract stays in place and the reason is shown.
6. Return to Sources or **Build knowledge graph**. Existing writing, voice and source files stay in the same project.

![GraphPaper 0.10 source discovery with direct imports and a visible partial provider failure](images/source-discovery-v0.10.webp)

*Actual application capture with synthetic test records. [Visual tour and capture provenance](VISUAL-TOUR.md).*

## Six research databases

| Database | Useful for | Access in the app |
|---|---|---|
| **OpenAlex** | Broad scholarly discovery across disciplines; keyword and meaning search | Basic access works without a key. An optional free personal key increases the allowance. |
| **PubMed** | Biomedical and life-science records, structured abstracts and author metadata | No key required for ordinary use; an optional NCBI key increases the request rate. |
| **Semantic Scholar** | Research across fields, abstracts and open-paper links | Anonymous access can be throttled; an optional service key provides its own allocation. |
| **arXiv** | Physics, mathematics, computing and other preprints | Public API; records retain their preprint labels. |
| **Crossref** | Publisher-deposited DOI metadata and bibliographic search | Public API; abstracts and access information are not always supplied. |
| **Europe PMC** | Life-science literature, abstracts and eligible open full text | Public API; a PMC identifier does not guarantee a downloadable full paper. |

These are research databases rather than general web search engines. Their free quotas and availability are set by the services. GraphPaper does not sell an additional search subscription. Optional keys are stored through the existing protected credential storage; the interface exposes presence flags, not the keys. Configure them under **Connections & settings → Scholarly database access**.

## Keywords or meaning

Under **Dates, access and result limits**, choose OpenAlex **Meaning search** to retrieve papers by the meaning of your question. This is OpenAlex's own search capability and does not require a separate writing-model or JEV connection. The other selected databases continue to use their supported keyword search.

OpenAlex meaning queries are limited to 2,000 characters and at most 50 records per query. Keyword searches can request up to 100 records per query per database. The actual effective limits, submitted query and provider warnings are recorded in the search log.

Year limits, labelled preprints and **Only records with confirmed open access** are optional filters. An unknown access status does not count as confirmed open access. An open-access label means a copy is reported available; the paper is marked full text only after readable text has actually been retrieved.

## Smart search with JEV

**Smart search** first retrieves real database records. It then uses your optional JEV connection for focused typed judgments:

- Whether each title and abstract concerns the actual question, including findings that challenge its premise.
- Whether the accessible abstract reports something useful for investigating the question.
- Whether the reported findings support, challenge or qualify an explicit premise, provide background, or leave the relationship unclear.
- Whether a particular methodological or evidential uncertainty needs the full paper.

The app interleaves provider/query results before selecting its bounded shortlist, so one large database cannot consume the entire assessment. It assesses at most 80 records per pass; unassessed records remain visible. Relevance is a model judgment, **not a probability that the paper is scientifically correct**. It does not silently include or exclude papers.

JEV also examines a small retrieved sample for a terminology gap. When the original search used OpenAlex keywords, no explicit query override or expanded query plan is active, and the typed decision is sufficiently confident, code can run **one additional OpenAlex meaning search for the same topic**. It cannot change your question, enable an unchecked database, generate an invented citation, or continue an unlimited search loop. Explicit queries and search mode choices take priority.

The status panel explains what happened; **System One** holds the questions, typed answers, provider/model, context hash and cache status. Ordinary code performs deduplication, date comparisons, rate limiting, counting and persistence. Saved writing-style preferences are excluded from research relevance judgments.

If JEV is off, unavailable or out of request budget, the database results are kept and the missing assessments are disclosed. You can later choose **Rank retrieved papers with JEV** without making a new database search. Changing the topic, eligibility criteria or relevant record data marks old assessments stale.

## Optional query planning

Open **Review or plan search queries** to enter your own queries or ask **Plan search queries** for up to three suggestions. This is the optional step that uses the configured extraction/writing model to propose search language. JEV can assess whether the suggestions preserve the question and avoid requiring a preferred answer. Planning prepares editable queries; it does not search the databases.

Database-specific overrides are available for deliberate syntax such as PubMed fields. Each override is sent once per run, rather than repeated for every general query. Plain-text services receive an appropriate lexical query, and transformations are recorded. Editing the topic clears earlier query expansions in the interface so an old question does not keep being searched by accident.

## Results, failures and provenance

**Latest search**, **All saved papers** and **Added to sources** keep the current run distinct from the project library. A new search does not erase earlier records, overwrite uploaded manuscripts or change prior screening decisions. Metadata-only, abstract-only, full-text and user-supplied content remain distinguishable.

The search log records actual submitted queries, timestamps, returned counts, limits, filters, duplicate merges, cache reuse, incomplete responses and provider errors. A failed service is shown as a failed service, not as evidence that no papers exist. Successful exact searches may be reused for 15 minutes to reduce unnecessary API traffic; failed or incomplete searches are not reused as complete results.

Duplicate matching uses persistent identifiers and cautious title/year matching. Conflicting strong identifiers stay separate. Provider provenance is combined while existing source text and human decisions are preserved. Newly reported retraction flags propagate to the imported source and graph warnings so they remain visible during writing.

Each project can save 600 research records. Source limits remain 600 in Science and 100 in other modes. Imports are checked as a complete selection before any source is added. Searches are bounded; they are not a guarantee of exhaustive coverage. Science's protocol, screening, appraisal and submission checks continue to describe the actual research performed.

## Agents use the same search

The MCP tools `configure_source_search`, `read_discovery` and `add_research_sources` expose this workflow to agents. Use `start_job` with `source-search`, `source-smart-search`, `source-plan`, `source-rank` or `source-fulltext` and poll the returned job. Read-only mode exposes saved discovery records without authorizing retrieval or model spending. [Agent setup and examples](AGENT-MCP.md).

## Implementation references

Provider contracts were checked against official documentation for this release: [OpenAlex authentication](https://help.openalex.org/api/authentication/), [OpenAlex semantic search](https://help.openalex.org/api/semantic-search/), [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/), [Semantic Scholar Academic Graph](https://api.semanticscholar.org/api-docs/graphs), [Crossref access](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/), [Europe PMC](https://europepmc.org/RestfulWebService), and [arXiv API](https://info.arxiv.org/help/api/user-manual.html).

The decision design follows TypeSafe's [re-ranking](https://docs.typesafe.ai/cookbooks/rerank_typesafe), [passage classification](https://docs.typesafe.ai/cookbooks/classifying_rag_passages), [confidence routing](https://docs.typesafe.ai/patterns/confidence-routing) and [model limitations](https://docs.typesafe.ai/model-jaggedness) guidance. Software tests use controlled fixtures; they do not establish live JEV accuracy for a particular scientific field.
