# The graph studio: ink, paper and space

![Actual v0.10.0 graph workspace using the included illustrative example.](images/god-nodes-v0.10.webp)
*Actual v0.10.0 graph workspace using the included illustrative example. [Capture details](VISUAL-TOUR.md).*

GraphPaper combines charcoal/ink-blue surfaces, colored graph semantics and a **real scanned sheet of graph paper** in a cool gray sidebar. Fine pencil and eraser marks sit around the edges, with the grid visible behind clear controls. The sidebar asset is bundled locally; viewing it does not call an image service or require an internet connection. Attribution appears at the bottom of the sidebar and in the package's `ASSET-CREDITS.md`.

## Navigate without losing the thread

Open any existing project's **Graph** tab. You do not need to rebuild the graph or upload its documents again.

**3D** arranges ideas through a volume, with relationships pulling connected ideas in X, Y and Z. Perspective and depth sorting make the arrangement readable as you rotate it. Drag the background to orbit. Hold **Shift** and drag to pan. Use the wheel or **+ / −** to zoom. Drag an individual node to arrange it. **Fit graph** brings the displayed nodes back into view; **Reset camera** restores the initial orientation; **Spread nodes apart** increases spacing. The minimap recenters the displayed view when clicked. **Expand graph** provides more room; Escape leaves the expanded view. Switch to **2D** for a flat, pannable diagram at any time.

This implementation does not require WebGL, an external graph service, or an extra model call. It runs within the existing Windows WebView2 and local browser interfaces. It is a genuinely rotatable spatial view using an SVG renderer, not a GPU/WebGL scene. There is no perpetual force simulation, auto-orbit or animation competing with reading.

The camera and manually arranged positions are stored on this device per project. They are view settings, not factual graph changes. They are not presently included in portable project exports.

When upgrading from an older layout, your previous arrangement remains available in **2D** while **3D** gets fresh spatial positions. Nodes you drag are remembered separately in each dimension. **Reset layout** restores generated positions for the current dimension only; it asks before clearing manually arranged positions. Your graph content and the other dimension's arrangement remain intact.

## Reduce density, without deleting the graph

The initial view shows at most **60 nodes**. Choose 40, 60, 100 or 180 in **Show**. At most **360 links** are drawn at once. The footer reports how much of the stored graph is being displayed. These are display budgets, not extraction or storage limits: the undisplayed data remains in the project.

The overview keeps a real connection for displayed hubs where the active filters and available node budget permit. Selecting an idea gives its matching neighbours priority over unrelated nodes in the overview. At least one real relationship per displayed neighbour is reserved before extra parallel relationships use the link budget. The selected idea's displayed-neighbour and relationship counts are separate from its full saved totals. A filter or display budget can make those numbers differ; increase **Show**, clear a filter, or focus the neighbourhood to explore more.

Search examines the **whole graph**, including titles, notes and relationship names, so a low-degree idea outside the initial overview is still reachable. Type filters select node kinds; connection filters select relationship families. Click a node and choose **Focus here**, or select **1 hop / 2 hops**, to isolate its neighborhood. **Reset filters** returns to the overview. Adaptive labels reduce collisions at distant zoom levels; select or hover an item for its full name.

## Find the main hubs with God nodes

Open **God nodes** above the graph to see up to ten of its most connected ideas. Each row shows the idea and its number of distinct neighboring nodes. Ranked hubs have a restrained ring and rank badge; turn highlighting off when you want a quieter view. The ranking always uses the **whole saved graph**, regardless of the current search, filters or display budget.

Choose a hub to clear the current search and type/connection filters, select that node, focus its immediate neighborhood, and fit both the hub and its displayed neighbours together. A god node is a highly connected idea; it does not need to connect to every node in the graph. If the inspector contains unsaved edits, GraphPaper asks what to do with them first. **Reset filters** returns to the overview. The hub list refreshes when the project graph changes, including edits and undo. Existing projects work immediately; no extraction, model request, re-upload or graph migration is required.

This adapts [Graphify’s degree-based god nodes](https://github.com/Graphify-Labs/graphify/blob/9d5aaf128f36a4b58fdff617434b3fb114dbbd19/graphify/analyze.py) to writing. Concepts remain eligible even without a code filename. Multiple relationships between the same two ideas count as one neighbor, in either direction. Self-links, missing endpoints and isolated nodes do not earn a hub rank. Ties use title and node ID for a stable order. All original relationship wording and direction remain stored.

Connectivity measures how many ideas meet at a node. It does not measure truth, source quality or importance to your particular argument. Follow the underlying sources before using a hub as evidence. Agents can read the same ranking through the [MCP adapter](AGENT-MCP.md).

## Read the connections, not just the dots

Node kinds use distinct colors and shapes: sources are blue squares, claims rose circles, themes cyan diamonds, evidence violet hexagons, and tensions/questions amber triangles. Imported type labels are retained; unrecognized types use the generic idea style.

Relationships use color **and** line pattern **and** arrow direction. The legend identifies support, opposition, citation, consequence, style, question and association families. Other relationship names receive a stable accent/pattern, with their exact text available on hover or selection. Classification is deliberately lexical; a colored line does not prove causation or validate the relationship. Existing source/target direction is preserved.

Click a connection itself or choose it in the selected node's connection list to inspect its endpoints and wording. Dense hub views show relationship labels on hover, keyboard focus or explicit connection selection, keeping repeated wording from obscuring the lines. Ordinary and unrelated connection lines remain readable after selection; the selected idea's relationships use stronger styling.

## Edit the graph itself

Click a node to edit its **Title, Type and Notes** in the inspector, then choose **Save node**. Click a line to edit **From, To, Relationship and Notes**, then **Save connection**. Names and wording are yours; the editor does not filter power language or call a writing model.

**Add node** creates a new idea. **Connect nodes** opens an endpoint-and-relationship dialog. Alternatively select a node, choose **Connect…**, and click the destination node. Deleting asks for confirmation. A node deletion removes that node and its incident edges, not the original documents, voice profile or manuscript.

Manual changes retain original source anchors and mark changed material as **proposed**. An old quote remains available to inspect; it does not automatically prove an edited claim. Existing generated angles and outlines remain stored and become outdated where applicable. No prose is silently regenerated.

**Undo edit** reverses up to 25 recent manual graph edits in this local project database. Graph and history commit atomically with version checks. Undo refuses to overwrite a graph that has since been rebuilt or replaced. It does not restore or overwrite the manuscript. Independent pin choices made after an edit are retained.

Unsaved inspector edits are guarded when changing selection or leaving the graph. Native close asks you to save/discard/stay rather than losing the inspector text; **Ctrl+S** saves the active graph edit. Browser close uses its unsaved-change warning. Editing is blocked while an extraction/writing job is active.

## The real paper

The image is **“Graph paper notepad (4562203394)” by Calsidyrose**, a scan of actual vintage graph paper, licensed **CC BY 2.0**. It was resized and converted to WebP. The interface renders its texture and grid in a neutral gray treatment; the bundled photograph itself is unchanged. Pencil and eraser accents are small CSS details. Original and bundled checksums are in `ui/assets/graph-paper.json`.

- [Original scan and attribution](https://commons.wikimedia.org/wiki/File:Graph_paper_notepad_(4562203394).jpg)
- [Creative Commons Attribution 2.0](https://creativecommons.org/licenses/by/2.0/)

## Verification scope

Automated checks exercise hub ranking over the full graph, duplicate/self-link handling, read-only API and MCP access, persistent node/edge edits, stale-write rejection, provenance preservation, deletion/undo, spatial transforms, rendering limits and full-graph search. Regression cases include a hub with 34 neighbours in a 600-node graph, both ordinary node selection and God-node navigation, visible connector styling, on-screen endpoints, and meaningful depth during orbit. Shared graph checks run in the browser and the compiled Windows application. The larger browser workflow also covers a synthetic 600-node/1,500-edge graph. The Windows release workflow exercises the existing Graphify action, voice reuse, native dialogs, save-on-close and fresh ZIP extraction. Workflow results record which checks passed. No private manuscript or user computer is part of these tests.

[Graph and JEV](GRAPH-AND-JEV.md) · [Reusable voices](VOICE-GRAPHS.md) · [Windows guide](WINDOWS.md)
