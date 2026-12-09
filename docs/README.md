# GraphPaper documentation

**Connect your sources. Find your angle. Write in your own voice.**

These guides cover **GraphPaper 0.12.0**. The Graph tab opens with expandable topics and a readable article library; use Connections when you want the spatial graph. Import an existing Word, Markdown or PDF article, continue editing its draft, and look up its existing citations. Search six research databases from any project, inspect returned papers, and add them directly to Sources. OpenAlex supplies keyword and meaning search; optional JEV assesses relevance and guides a bounded follow-up. [Download for Windows](https://github.com/AronAxe/GraphPaper/releases/latest) · [Release notes](RELEASE-0.12.0.md) · [See the interface](VISUAL-TOUR.md)

## Start here

| You want to… | Read |
|---|---|
| Continue a draft you already wrote and find its cited sources | [Import an existing article](IMPORT-ARTICLE.md) |
| Search a topic and add papers without uploading them again | [Find sources](SOURCE-DISCOVERY.md) |
| See the real application before installing | [Visual tour](VISUAL-TOUR.md) |
| Inspect JEV decisions, save corrections and configure routing | [System One decision studio](SYSTEM-ONE.md) |
| Finish a first project | [Getting started](GETTING-STARTED.md) |
| Install or upgrade without losing work | [Windows installation](WINDOWS.md) |
| Choose models, Codex sign-in and reasoning depth | [Models and reasoning](CONNECTIONS.md) |
| Connect a local AI agent over MCP | [Connect an AI agent](AGENT-MCP.md) |
| Get a quick answer about graphs, voices or costs | [Frequently asked questions](FAQ.md) |

## Choose your writing workflow

| Mode | Purpose | Guide |
|---|---|---|
| Nonfiction | Develop a source-linked article or essay; argue a case or investigate a question | [Nonfiction workflow](NONFICTION.md) |
| Polemic | Defend your thesis with conviction, wit and your chosen rhetorical force | [Polemic and authorial intent](POLEMIC.md) |
| Fiction | Build characters, scenes and consequences while preserving canon | [Fiction workflow](FICTION.md) |
| Science | Search scholarly databases, screen evidence and prepare an APA manuscript | [Science workflow](SCIENCE.md) |

**Sources → Graph → Angles → Outline → Write.** Every mode has Find sources; Science adds protocol, screening and appraisal controls. **System One** exposes the focused judgments and policies that guide the work. In an existing project, **current mode · Change** switches writing mode without deleting the sources, graph, voice or manuscript. Review the brief and refresh affected generated work afterward.

## Work with your material

| Guide | Covers |
|---|---|
| [Import an existing article](IMPORT-ARTICLE.md) | Word, Markdown and PDF manuscripts, citation matching, review and continuation |
| [Find sources](SOURCE-DISCOVERY.md) | Six databases, OpenAlex meaning search, JEV relevance, direct import and search logs |
| [Projects and sources](PROJECTS-AND-SOURCES.md) | Uploads, source roles, project Inbox, local storage and backups |
| [Expandable graph studio](GRAPH-STUDIO.md) | Topic layers, article descriptions, whole-project search, 3D/2D connections, God nodes, editing and undo |
| [Graph exploration and JEV](GRAPH-AND-JEV.md) | Extraction, Graphify, evidence status, paths, pins and bounded typed decisions |
| [System One](SYSTEM-ONE.md) | Decision receipts, source selection, fidelity repair, research triage, feedback, local preference learning and approved routing |
| [Reusable voice graphs](VOICE-GRAPHS.md) | Save a voice once, train separately, edit its graph, reuse it and inspect overlays |
| [Author voice and prose tools](VOICE-AND-PROSE.md) | Style direction, Humanize, Deslop, comparison and explicit acceptance |
| [Exports and APA](EXPORTS-AND-APA.md) | Cited PDF and Word manuscripts, Markdown, HTML, backups and scientific export packages |

## Try it without model calls

Open **The city after dark**, the included illustrative example. In the Graph tab, open a topic to read its ideas, then follow the breadcrumbs back. **Articles & sources** shows the underlying material and its linked ideas. Choose **Connections** for the spatial graph: orbit, switch to 2D, or open **God nodes** to inspect a hub. Map navigation, hub discovery and manual graph editing do not call a model.

Next, open Angles, edit a thesis and explore Outline and Write. These are your editorial decisions. Model calls start only when you explicitly run a generation or analysis action. Opening the **System One** desk only reads saved results; **Evaluate current work** explicitly runs JEV after provider configuration and consent.

For an existing learned voice, use **Your writing voice → Save as reusable voice**. In another project, choose it in **My voices → Use in this project**. Saving the existing profile and applying it require no retraining or model request.

## Upgrade notes for existing projects

The visual redesign and System One upgrade do **not** require rebuilding graphs or re-uploading sources. Saved voices are independent of the article evidence. Your current instructions override saved style defaults and reusable corrections; rhetorical force is separate from evidence detail. Model routing is off unless you explicitly enable it and name approved alternatives.

Source changes may require a graph rebuild. Brief, mode or voice changes instead call for refreshing affected angles or outlines using the existing graph. [Recovery and common problems](TROUBLESHOOTING.md).

## Reference and maintenance

[Privacy and security](SECURITY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Architecture](ARCHITECTURE.md) · [Integration reference](INTEGRATIONS.md) · [Development](DEVELOPMENT.md) · [Validation](QUALITY.md) · [Releases and packaging](PUBLISHING.md).

The repository's `docs/` files are the maintained source for this wiki. Navigation, internal links and images are rendered from the same content. The publishing process checks for independent wiki edits rather than silently replacing them. Historical release notes remain available and are labelled by version.
