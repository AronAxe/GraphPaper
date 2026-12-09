# GraphPaper 0.11.2 — Visible connections and a volumetric graph

## Connected hubs look connected

Selecting an idea now gives its actual neighbours priority in the displayed graph. Previously, unrelated nodes with higher global degree could fill the overview budget and leave a selected hub without any of its connections on screen. Repeated relationships between one pair of ideas no longer consume the entire connection budget before other displayed neighbours receive a line.

Before selection, the overview also retains a real connecting line for displayed hubs where the active filters and available node budget permit.

Choosing a God node fits the hub and its displayed neighbours together. The previous camera calculation could fit a neighbourhood and then push the neighbours outside the viewport while centering the hub. The view reports how many of the selected idea's neighbours and relationships are actually drawn, separately from its full saved connection count.

Ordinary connections remain readable before and after selection. A selected connection receives stronger emphasis while other connections retain useful contrast. Dense hub views reveal relationship labels on hover, keyboard focus or explicit connection selection instead of layering every label over the hub.

## A graph with depth

The 3D layout distributes nodes through a volume and uses relationships to arrange them in all three dimensions. Rotating it reveals depth between ideas and communities. The former layout arranged nodes mostly in X and Y, with a thin, fixed depth offset.

The 2D view remains available. View geometry is local to the device and separate from the saved nodes, relationships, sources and manuscript. Existing graphs can use these corrections immediately without rebuilding, importing their sources again or calling a model.

An older saved arrangement is preserved in **2D** while **3D** receives fresh spatial positions. New manual arrangements are remembered separately in each dimension. **Reset layout** clears manual positions only in the current dimension, after confirmation, without changing your graph content.

## Upgrade

Save your work, close GraphPaper, extract the complete Windows ZIP into a new folder and launch its `GraphPaper.exe`. Keep `_internal` beside the executable. Confirm **0.11.2** in the sidebar, then open your existing project's Graph tab.

See the [graph studio guide](GRAPH-STUDIO.md) for hub navigation, visible counts, depth and editing controls.

## Verification

Regression cases cover a hub with 34 neighbours in a 600-node graph, connection-budget fairness, filtered views and endpoint preservation. Geometry checks verify meaningful depth and fitting all displayed neighbours around the selected hub. Shared browser and packaged Windows checks exercise the actual SVG node and line positions, visible line styling and rotation. Publication remains gated on the compiled app and fresh-download checks.
