# GraphPaper 0.9.0 — God nodes and gray paper

Find the main hubs in your writing graph, jump into their neighborhoods, and work against a calmer gray paper sidebar. This release also updates the bundled official Graphify runtime to **0.9.125**.

## Find your way through the graph

Open **Graph → God nodes**. The panel lists up to ten of the most connected ideas with their neighbor counts. Small rings and rank badges identify those hubs in the graph; highlighting can be switched off. Choose an entry to select and center that node, clear the current search and type/connection filters, and show its immediate neighborhood. Unsaved inspector changes are guarded before navigation.

Rankings use the entire saved graph, including nodes outside the display budget. They refresh after graph changes, including editing and undo. The feature works on existing projects without rebuilding graphs, re-uploading documents or calling a model.

The ranking adapts [Graphify’s degree-based hub method](https://github.com/Graphify-Labs/graphify/blob/9d5aaf128f36a4b58fdff617434b3fb114dbbd19/graphify/analyze.py) to writing concepts. It counts distinct neighboring ideas, so parallel or reversed relationships do not artificially boost a hub. Self-links, missing endpoints and isolated nodes are excluded from ranking. Ideas do not need code filenames. Connectivity helps navigation; it does not certify evidence or decide which argument you should make.

Local agents can use the same result through the read-only MCP tool `god_nodes(project_id, limit=10)` or `GET /api/projects/PID/graph/god-nodes?limit=10`. Both expose the project version and actual node/source IDs, with a limit of 1–50.

## A calmer paper sidebar

The sidebar uses cool gray surfaces and the existing licensed photograph of real graph paper, with its grid still visible. Subtle pencil and eraser details add texture around the controls. Both workspace themes retain the neutral paper treatment.

## Updated Graphify runtime

The Windows ZIP includes [Graphify 0.9.125](https://pypi.org/project/graphifyy/0.9.125/), updated from 0.9.80. The package checks PyYAML and includes the required Apache license, MIT component license and NOTICE. Source installations require Python 3.11.5 through 3.14. Windows users do not need to install Python or Graphify separately.

Graphify continues to use the configured extraction model and reasoning settings, including Codex sign-in. Existing request accounting, cancellation, source provenance and proposed relationship status remain in place. Native extraction remains available.

## Upgrade and verification

Download the Windows x64 ZIP and extract the complete folder before launching `GraphPaper.exe`. Existing projects are stored separately from the executable. God nodes reads their current graphs immediately. Follow the [Windows upgrade guide](https://github.com/AronAxe/GraphPaper/blob/main/docs/WINDOWS.md) for storage paths and backups when changing computers.

The release is gated on backend and MCP tests, actual upstream Graphify process tests with controlled provider responses, browser interaction checks, and compiled Windows/fresh-ZIP validation. The release’s linked workflow records the completed results. These checks cover operation and integration; they do not measure live-model extraction quality.

[Graph studio guide](https://github.com/AronAxe/GraphPaper/blob/main/docs/GRAPH-STUDIO.md) · [Agent setup](https://github.com/AronAxe/GraphPaper/blob/main/docs/AGENT-MCP.md) · [Complete changelog](https://github.com/AronAxe/GraphPaper/blob/main/CHANGELOG.md)
