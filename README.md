# GraphPaper

<img src="docs/images/graphpaper-header-paper.webp" alt="GraphPaper — Graph-first AI writing studio" width="1280">

<p align="center"><strong>Connect your sources. Find your angle. Write in your own voice.</strong></p>

<p align="center">
  <a href="https://github.com/AronAxe/GraphPaper/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/AronAxe/GraphPaper?style=flat-square&amp;color=79a87d"></a>
  <a href="https://github.com/AronAxe/GraphPaper/actions/workflows/quality.yml"><img alt="Live quality workflow status" src="https://img.shields.io/github/actions/workflow/status/AronAxe/GraphPaper/quality.yml?branch=main&amp;style=flat-square&amp;label=checks"></a>
  <a href="docs/WINDOWS.md"><img alt="Windows x64 desktop" src="https://img.shields.io/badge/desktop-Windows%20x64-557e98?style=flat-square"></a>
  <a href="pyproject.toml"><img alt="Source edition Python 3.11.5 through 3.14" src="https://img.shields.io/badge/source-Python%203.11.5%E2%80%933.14-557e98?style=flat-square"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/github/license/AronAxe/GraphPaper?style=flat-square&amp;color=b29561"></a>
  <a href="https://github.com/AronAxe/GraphPaper/wiki"><img alt="Read the wiki" src="https://img.shields.io/badge/docs-Wiki-79a87d?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://github.com/AronAxe/GraphPaper/releases/latest"><strong>Download for Windows</strong></a> ·
  <a href="docs/GETTING-STARTED.md">Quick start</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="https://github.com/AronAxe/GraphPaper/wiki">Wiki</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

GraphPaper is a **local-first writing studio for nonfiction, fiction, polemic and scientific manuscripts**. Search for research or upload your own material, explore its knowledge graph, choose a direction, shape the outline and refine the draft—all in a Windows desktop interface.

Use **Codex / ChatGPT sign-in** or your own model API. Keep control of the argument, the evidence and the final words. **Polemic and argument-led nonfiction preserve your thesis and voice across angle selection, outlining and review.** [Continue an existing project in Polemic](docs/POLEMIC.md).

**New in 0.12.0: an expandable research map.** The Graph tab now opens with named topic groups and readable descriptions. Open a group to explore a smaller layer, or choose **Articles & sources** to read full titles, saved abstracts and the ideas attached to each source. Breadcrumbs lead back to the overview. **Connections** opens the 2D/3D graph when you want to explore relationships. Existing projects use the map immediately, without rebuilding or model calls. [Map guide](docs/GRAPH-STUDIO.md) · [Release notes](docs/RELEASE-0.12.0.md)

**Fixed in 0.11.2: visible hub connections and proper graph depth.** Selecting an idea keeps its connected neighbours in view, and God-node navigation fits the whole displayed neighbourhood. Clearer lines and displayed-versus-total counts make connections easier to follow. The 3D layout distributes ideas through a volume. Existing projects work without rebuilding their graphs. [Release notes](docs/RELEASE-0.11.2.md)

**Fixed in 0.11.1: current models and recorded writing choices.** Refresh the Codex model catalogue with an updated bundled runtime, including GPT-6.2 Sol and Astra metadata. Graphify accepts your explicit model ID with provider-default reasoning even if older suggestions omit it. Normal angle selections now supply reusable System One preferences, with clear progress toward its optional preference ranker. [Release notes](docs/RELEASE-0.11.1.md)

**New in 0.11.0: continue an article you have already started.** Choose **Import article** on the welcome screen, in Sources or in Write. Load **Word (`.doc` / `.docx`), Markdown or PDF**, keep the manuscript editable, and automatically look up its existing references. Review uncertain matches and connect the article and cited works in its graph. Optional full-text retrieval and idea extraction use the existing research and model connections. [Import guide](docs/IMPORT-ARTICLE.md) · [Release notes](docs/RELEASE-0.11.0.md)

**Find sources without leaving GraphPaper.** Open **Sources → Find sources** in any project. Search **OpenAlex, PubMed, Semantic Scholar, arXiv, Crossref and Europe PMC**, inspect papers and add selected abstracts or metadata directly as cited sources. Ordinary search needs no AI connection. **Smart search** uses JEV to assess real results and choose a bounded follow-up; OpenAlex also supports meaning-based search. [Source discovery guide](docs/SOURCE-DISCOVERY.md).

**Humanizer v4.** Humanize uses the 26-pattern method from [blader/humanizer](https://github.com/blader/humanizer): rewrite the manuscript, inspect what remains, revise when needed, then check fidelity to the original. Your voice and factual meaning guide every stage. [Humanize and Deslop](docs/VOICE-AND-PROSE.md)

**Agents and cited exports.** Connect a local AI agent to GraphPaper through MCP. In Nonfiction and Polemic, Preview and Split show numbered references. Use **Write → Export draft** to save a PDF or editable Word document with the same citations and bibliography. [Agent setup](docs/AGENT-MCP.md) · [Export guide](docs/EXPORTS-AND-APA.md)

**The System One decision studio.** JEV guides source selection, graph exploration, targeted intent repair, edit checks and research triage. Inspect its questions, distributions and resulting actions, save reusable corrections, and train a local preference ranker on your own feedback. Optional model routing uses only alternatives you approve. [System One controls and validation scope](docs/SYSTEM-ONE.md).

**External Graphify supports Codex sign-in and per-model reasoning.** The Windows release includes the public runtime; there is no extra API-key requirement or duplicate Native pass. [Graphify setup and distribution](docs/UPDATE-0.3.1.md)

**The graph studio.** Begin with topics and source articles, expand only the layer you need, and read an idea before exploring its connections. The spatial view still supports orbiting, hubs, neighborhood focus, and direct node and connection editing. Ink-blue surfaces and a cool gray sidebar made from a real scanned sheet of graph paper. [Explore the graph controls](docs/GRAPH-STUDIO.md).

**Windows startup fix in 0.7.1:** downloaded runtime files are checked against this build and unblocked only after your permission. The complete ZIP is now tested with simulated Internet download marks. [Startup help](docs/WINDOWS.md#downloaded-runtime-permission).

## How GraphPaper works

![GraphPaper workflow: sources to graph, angles, outline, draft, review and export, guided by your brief and reusable voice with optional Science research and JEV decision support](docs/images/graphpaper-workflow.svg)

Sources become a navigable graph, then an angle you choose, an outline you can edit and a draft you control. Your brief and saved voice guide the writing, while optional JEV helps evaluate candidates and editorial decisions.

## Four ways to write

| Mode | Start with | Build toward |
|---|---|---|
| **Nonfiction** | Articles, documents, notes and a question | A distinctive, source-linked essay or article |
| **Polemic** | A position, your reasoning and your own writing voice | An argument with conviction, wit and factual precision—not compulsory balance |
| **Fiction** | A premise, characters and the rules of your world | Scene-driven writing with a continuity ledger |
| **Science** | A research question and an explicit search protocol | An evidence-led manuscript, APA references and an auditable research package |

**Sources → Graph → Angles → Outline → Write**

**Find sources** brings database search to every mode. Science adds protocol, screening and evidence appraisal controls to its **Research** desk. **System One** makes the decision layer visible across the workflow. [Explore the workflows →](docs/README.md)

## Open the studio

1. Download the **Windows x64 ZIP** from [Releases](https://github.com/AronAxe/GraphPaper/releases/latest)—not GitHub’s “Source code” archive.
2. Extract the entire folder and open **`GraphPaper.exe`**. Keep `_internal` beside it. **No separate Python installation is needed.**
3. Create a project, open **Find sources** or add your own material, and begin. Database search and the included examples work without an AI connection.
4. When you want AI writing or Smart search, open **Connections & settings**. Configure your writing provider, your optional JEV connection, or both. Permit cloud processing before sending project material to a model.

The portable build needs Microsoft Edge WebView2 and is currently unsigned. Existing projects live separately from the executable. [Windows setup and upgrades →](docs/WINDOWS.md)

**Reusable voice graphs.** Save a voice once, select it in any project, and keep its training pieces separate. JEV receives compact graph context with automatic request sizing—not the article pile. [Voice graphs and author control](docs/VOICE-GRAPHS.md)

## What makes it useful

- **Explore one layer at a time.** Open named topics, read full article titles and descriptions, then inspect an idea and its sources. Search reaches material throughout the project. Open the spatial connections view when needed, edit relationships, pin ideas and choose your own angle.
- **Keep your voice.** Save a reusable voice graph from your writing samples or selected articles, then apply it across projects without retraining. Edit its habits and influence; your current instructions remain in charge.
- **Improve prose without losing the original.** Humanize and Deslop offer separate or combined passes, protected factual spans, side-by-side proposals and explicit acceptance.
- **Work from a project folder.** Drop documents into a project’s Inbox. Role-specific subfolders distinguish evidence, canon, inspiration and voice samples; idle-time imports do not trigger paid model calls.
- **Choose where reasoning happens.** Configure writer, editor and extraction models separately, with provider-native reasoning controls. Optional JEV evaluates graph candidates, evidence gaps and revision decisions.
- **Find source material in the app.** Search six research databases, including OpenAlex. Preview and add papers directly; keep current results distinct from your saved library. JEV can rank relevance, while your source choices stay yours.
- **Do traceable literature work.** Record real queries, limits, provider failures and duplicate merges; screen papers, inspect accessible text and export the search log with the manuscript.

## Inside GraphPaper

![GraphPaper 0.10 source discovery with six databases and papers added directly to sources](docs/images/source-discovery-v0.10.webp)
*Search, inspect and add papers in the same project. Actual v0.10.0 interface with clearly labelled synthetic test records. [Find sources](docs/SOURCE-DISCOVERY.md).*

![GraphPaper 0.10 spatial graph studio with real graph-paper sidebar](docs/images/god-nodes-v0.10.webp)
*Actual v0.10.0 capture with the God nodes panel and gray scanned-paper sidebar. [Visual tour and capture provenance](docs/VISUAL-TOUR.md).*

<details>
<summary><strong>Smart search, Science, writing and reusable voices — v0.10 screenshots</strong></summary>

![GraphPaper 0.10 Smart search with visible JEV relevance and meaning-search follow-up](docs/images/smart-source-discovery-v0.10.webp)
*Typed JEV judgments rank retrieved papers and can select one follow-up search. The displayed scores use controlled test responses, not a live accuracy evaluation.*

![GraphPaper 0.10 Science research desk](docs/images/research-v0.10.webp)
*Actual interface with clearly labelled synthetic workflow-test material.*

![GraphPaper 0.10 writing workspace](docs/images/writing-v0.10.webp)

![GraphPaper 0.10 reusable voice library](docs/images/reusable-voice-v0.10.webp)
*The editable voice mini-graph, with a synthetic style example. Save once, reuse across projects.*

</details>

## Your models, your material

**Writing connections:** Codex / ChatGPT OAuth, OpenRouter, OpenAI-compatible APIs, local endpoints and direct Anthropic. Codex reasoning options follow its model catalog; there is no universal “ultra” setting. **JEV is a separate, optional OpenRouter/TypeSafe connection.** [Models and reasoning →](docs/CONNECTIONS.md)

Projects and revisions are stored locally. Cloud generation sends task-relevant material to the providers you authorize; local-first does **not** mean cloud models run offline. Windows API-key storage uses DPAPI. Codex maintains a separate account directory. [Privacy and security →](docs/SECURITY.md)

A graph suggests connections; it does not prove them. Science keeps capped searches, preprints and abstract-only evidence visible. APA export prepares a manuscript for author review—it does not confer journal acceptance or ethics approval. [Science workflow →](docs/SCIENCE.md)

## Documentation and development

[Getting started](docs/GETTING-STARTED.md) · [Find sources](docs/SOURCE-DISCOVERY.md) · [System One](docs/SYSTEM-ONE.md) · [Project folders](docs/PROJECTS-AND-SOURCES.md) · [Author voice](docs/VOICE-AND-PROSE.md) · [Graph and JEV](docs/GRAPH-AND-JEV.md) · [Exports and APA](docs/EXPORTS-AND-APA.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

For implementation details, tests and builds, see the [developer guide](docs/DEVELOPMENT.md) and [architecture](docs/ARCHITECTURE.md). Recorded release validation is separate from the live CI badge: [test reports and scope](docs/QUALITY.md).

**[MIT licensed](LICENSE) · Created by Aron Bijl.** External runtimes and services retain their own licenses and terms.
