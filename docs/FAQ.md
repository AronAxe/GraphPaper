# Frequently asked questions

These answers describe GraphPaper **0.10.0**. For error-specific steps, see [Troubleshooting](TROUBLESHOOTING.md).

## Can GraphPaper find sources, or do I have to supply everything?

Choose **Sources → Find sources** in any project, enter a topic and search OpenAlex, PubMed, Semantic Scholar, arXiv, Crossref or Europe PMC. Inspect results and **Add to sources** directly. Uploads, pasted text, URL imports and project Inbox files remain available. Science adds protocol, screening, appraisal and APA manuscript tools; searching is not restricted to Science mode. [Find sources](SOURCE-DISCOVERY.md).

## Do I need an AI connection to search?

No. **Search databases** makes no writing-model or JEV calls. OpenAlex **Meaning search** uses OpenAlex's own search capability and also needs no separate AI connection. Public database access is subject to each service's quotas; optional OpenAlex, NCBI and Semantic Scholar keys are separate from model credentials.

**Smart search** uses optional JEV judgments to rank real returned titles and abstracts and may choose one extra OpenAlex meaning search. It does not need a writing model. Missing JEV assessments are disclosed and database results remain available. **Plan search queries** is the separate step that uses the configured extraction/writing model to propose search language; it does not execute a database search.

## Does adding a paper mean the full text was read?

Only if readable full text was actually retrieved or you attached and confirmed the complete paper. A result can contain metadata or an abstract only, and the app retains that label after import. **Fetch open full text** tries available copies; failures leave the earlier material in place. An open-access label or a JEV relevance score does not establish that the full paper was read or that its findings are correct.

## Do I need to rebuild my graph after upgrading?

No. Open the existing project's Graph tab. The new renderer works with stored graphs. Rebuild when source material changes and you need fresh extraction, not merely because the interface changed. [Graph studio](GRAPH-STUDIO.md).

## Why am I seeing only 60 nodes?

In the optional **Connections** view, that is the default display budget, not the size of the stored graph. The default **Map** uses expandable groups instead. **Show** offers 40, 60, 100 or 180 nodes; at most 360 connections are drawn at once. Search examines the whole graph, including nodes outside the current overview. Nothing is deleted by a display filter.

## How do I untangle a dense graph?

Start in **Map**, open a topic and expand one layer at a time. **Articles & sources** lets you read full titles and source descriptions before following ideas. Search reaches the whole project; breadcrumbs return to the overview. Open **Connections** only when you want the spatial relationships. There, **Focus here**, type filters, **Spread nodes apart** and **Fit graph** remain available. [All controls](GRAPH-STUDIO.md#navigate-without-losing-the-thread).

## Can I edit the graph rather than just look at it?

Yes. Click a node or a connection, edit its fields and choose **Save node** or **Save connection**. **Add node**, **Connect nodes** and confirmed deletion are available. **Undo edit** can reverse up to 25 recent manual graph edits, but does not overwrite a graph that has since been rebuilt or replaced. Source documents and the manuscript are separate from these edits.

## Is 3D a real interactive view?

Yes: XYZ positions are projected with perspective and depth sorting, and you can rotate the view. It is rendered using SVG, not WebGL, so it does not require a separate GPU graph engine. It is not a generated mockup. Camera and arranged positions are local view settings and are not currently part of a portable project export.

## How do I reuse my writing voice?

Save the profile under **Your writing voice → Save as reusable voice**. In another project, select it in **My voices → Use in this project**. The compact voice graph is applied without copying the training articles or running a model. To create a new voice, add material under the library's Training pieces and learn it once. [Reusable voices](VOICE-GRAPHS.md).

## Can a voice force polite language or override my current brief?

The saved voice is a default, not an editor with veto power. Your current brief and explicit instructions take precedence. Strong language, sarcasm, satire and indignation are valid choices; rhetorical force does not require lowering evidence requirements. Use Polemic or Nonfiction's **Develop and defend my position**, then refresh old angles. [Authorial intent](POLEMIC.md).

## Does Codex sign-in also authenticate JEV?

No. Codex supplies the writing/extraction route. JEV has a separate OpenRouter or TypeSafe connection and is optional. With it off, writing remains available and missing evaluations are not presented as real scores. [Connections](CONNECTIONS.md#optional-jev).

## Why did an older version say JEV exceeded 60,000 characters?

That was an application request-sizing failure. Since v0.5, requests are checked by their serialized UTF-8 size and split by questions/candidates before sending. JEV receives compact voice context, not the raw training library. An indivisible oversized optional decision remains explicitly unscored rather than aborting completed writing. The 60 KB budget is GraphPaper's transport budget, not a universal JEV limit. [Request sizing](VOICE-GRAPHS.md#why-jev-no-longer-receives-the-whole-heap).

## Do I need to install Graphify separately?

Not for the Windows release. Select **Graphify (external process)** and leave **Custom Graphify executable** empty to use the included 0.9.125 runtime. **Check Graphify runtime** makes no model call. An explicit custom path takes precedence and must be compatible. [Setup](CONNECTIONS.md#external-graphify).

## What uses model allowance or API credit?

Extraction, learning a voice, generating angles/outlines/drafts, query planning, model review and prose-editing passes can make calls. Smart search and explicit relevance ranking use JEV when connected and authorized; full-text retrieval can use JEV to prioritize papers. Basic database search and OpenAlex meaning search make no model calls. Navigation, manual edits, applying a saved voice, exporting and local prose inspection also make none. A connection test makes a small real call. URL fetching and database requests are separate network operations. Missing provider cost is unknown, not free; cancellation cannot refund a submitted request.

## Where are my projects, voices and backups?

The normal Windows directory is `%LOCALAPPDATA%\GraphPaper`. SQLite holds project state and the global voice library; project folders hold imports and preserved originals. Project JSON exports include the project's applied compact voice snapshot, not the complete global training library or revision history. Close the application and back up its data directory for complete local history; protect credentials in that backup. [Storage and recovery](PROJECTS-AND-SOURCES.md).

## Does Science mode perform experiments or guarantee journal acceptance?

No. It supports scholarly search, screening, source appraisal and manuscript preparation. Do not represent a literature-based manuscript as an experiment the software conducted. APA formatting and an export checklist do not replace author verification, editorial peer review or ethics approval. [Science workflow](SCIENCE.md).

[Getting started](GETTING-STARTED.md) · [Visual tour](VISUAL-TOUR.md) · [Troubleshooting](TROUBLESHOOTING.md)
