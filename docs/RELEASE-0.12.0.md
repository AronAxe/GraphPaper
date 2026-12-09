# GraphPaper 0.12.0 — An expandable research map

## Start with a manageable overview

The Graph tab now opens in **Map**, with named topic groups, full readable titles and descriptions. Open a group to see its next layer. Large groups split into smaller layers; breadcrumbs let you return without manually rearranging hundreds of nodes. Each layer stays bounded while every saved idea remains reachable.

Groups use the graph's saved community structure and relationships. Their labels and descriptions come from existing material. Opening the map does not send documents to a model, change the saved graph, or run another extraction.

## Understand the articles behind the ideas

**Articles & sources** provides a separate way into the material. Browse complete titles and author information, open a saved abstract or a clearly labelled source excerpt, read the source, and explore the ideas linked to it. Missing abstracts and missing source links are stated rather than filled with invented text.

The project overview also keeps a saved thesis or direction in sight. Search covers ideas and sources throughout the project, including those outside the currently open layer.

## Connections when you need them

**Connections** opens the existing 2D/3D graph. From a group or idea, open its connections to inspect a smaller part of the graph. God nodes, relationship styles, spatial controls and the editable inspector remain available. Return to Map for the organized overview.

Navigation preserves sources, graph content, manuscript and manually arranged node positions. Existing projects use the new view without rebuilding. Unsaved inspector edits remain guarded when changing selection or view.

## Upgrade

Save your work, close GraphPaper, extract the complete Windows ZIP into a new folder and launch its `GraphPaper.exe`. Keep `_internal` beside it. Confirm **0.12.0** in the sidebar, then open your existing project's **Graph** tab.

See the [graph studio guide](GRAPH-STUDIO.md) for topic layers, articles, editing and spatial navigation.

## Verification

The hierarchy tests cover bounded layers, reachability, stable grouping, source provenance and large graphs. Shared browser and Windows checks use a dense synthetic research project with long article titles, descriptions, source links and cross-topic relationships. They exercise expansion, back navigation, search, source reading, editing guards and transitions to the spatial graph. The Windows release remains gated on the compiled application and a fresh ZIP extraction with download marks.
