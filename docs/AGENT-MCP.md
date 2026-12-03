# Connect an AI agent to GraphPaper

The GraphPaper MCP adapter lets a local agent open projects, read sources and graph records, edit drafts, apply saved author voices, run GraphPaper jobs, and export manuscripts. It uses the same workspace and project versions as the running GraphPaper app.

## 1. Start GraphPaper

To share your desktop workspace, close GraphPaper and launch the updated build from PowerShell with a fixed local port.

~~~powershell
.\GraphPaper.exe --agent-port 8765
~~~

From a source checkout with desktop dependencies installed, use `python -m graphpaper.desktop --agent-port 8765`. In **Connections & settings**, find the displayed project storage path. Use that path as `--data-dir` in the MCP configuration.

For a separate workspace, start the [headless backend](../skills/graphpaper/references/setup.md#2-run-without-a-window) with `gp.py serve --data-dir` and the same port. Point the adapter at that data directory. The desktop and headless host should use separate data directories when running at the same time.

## 2. Register the MCP server

From the GraphPaper source folder, install the MCP client dependency into the Python environment you want the agent to use. Python 3.11 or later is required. For the Windows build, the adapter scripts are in the `agent` subfolder.

~~~powershell
python -m pip install -r .\skills\graphpaper\scripts\requirements-mcp.txt
~~~

For a Windows build, use `.\agent\requirements-mcp.txt`. In your agent’s local MCP settings, register a stdio server with the absolute Python executable and script paths. Replace the example paths with yours.

~~~json
{
  "mcpServers": {
    "graphpaper": {
      "command": "C:/Tools/graphpaper-agent/Scripts/python.exe",
      "args": [
        "C:/Tools/GraphPaper/skills/graphpaper/scripts/graphpaper_mcp.py",
        "--url", "http://127.0.0.1:8765",
        "--data-dir", "C:/Users/You/AppData/Local/GraphPaper",
        "--export-dir", "C:/Users/You/Documents/GraphPaper Exports"
      ]
    }
  }
}
~~~

Use `agent/graphpaper_mcp.py` for the script path in the Windows build. For clients that use TOML, put the same `command` and `args` values under `[mcp_servers.graphpaper]`. Restart or reload your MCP client, then ask it to list your GraphPaper projects.

## 3. Use it in a writing task

> Open my polemic in GraphPaper. Read the brief and the sources cited in the draft. Flag any mismatches before changing the prose. Save a Word copy when the citations are ready.

- Start with `list_projects`. Use `read_project` to inspect the draft, outline, angles, sources, graph, or editorial review. Use `read_source` for the underlying passage.
- Use `god_nodes(project_id, limit=10)` to find hubs across the entire saved writing graph, including nodes outside the current display. It returns node IDs, labels, distinct-neighbor counts, centrality, community and source IDs, plus the project version. Use those actual IDs with `read_project` and `graph_path`. This is a local read operation, available with `--read-only`; it makes no model calls. Connectivity is a navigation aid, not evidence strength. Limits are 1–50.
- Use the latest version returned by `read_project` for edits. If GraphPaper reports a conflict, reconcile the draft with the newer version before saving again.
- Use `start_job` for authorized retrieval or model actions, then poll `job_status` with the returned ID. GraphPaper uses its configured provider and account for model actions.
- Use `export_manuscript` to save PDF, Word, or other supported exports to the configured folder. A filename stem like `my-article` creates `my-article.pdf` for a PDF export. Pick a new name if the file already exists.

The adapter connects to `127.0.0.1` and checks the expected workspace. When you start the desktop with `--agent-port`, GraphPaper writes a fresh connection token inside its data directory. The adapter reads it automatically. Use a private workspace folder and register GraphPaper with clients you trust with its writing and sources.

Add `--read-only` to expose inspection tools only. Omit `--export-dir` to leave file exports unavailable. These settings control what the MCP server offers the client. Use the [agent skill](../skills/README.md) for file uploads and backend setup.

## Find research sources through an agent

Source search works in every writing mode and shares the app’s paper and source libraries. A typical agent sequence is:

1. Read the project and its latest version. Call `configure_source_search` with that version, the topic, selected databases and limits. It saves settings without making external requests.
2. Start `source-search` for database-only retrieval, or `source-smart-search` for retrieval plus optional JEV judgments. No writer model is required for either action. Poll `job_status`.
3. Read `read_discovery` with `view="records"` and inspect actual abstracts, identifiers and content scopes. Use its pagination rather than assuming the first page is the whole library. Read `view="searches"` for failures, caps and submitted queries.
4. After the selection is authorized, call `add_research_sources` with the latest project version and actual returned paper IDs. Abstracts or metadata become sources immediately; read them with `read_source`.
5. Optionally start `source-fulltext` for included papers, then inspect each result’s scope and error. Build the graph when the selected material is ready.

`source-plan` optionally prepares editable queries using the configured extraction model; it does not retrieve papers. `source-rank` asks JEV to assess existing results without repeating database requests. `--read-only` exposes `read_discovery` but not search configuration, import or job execution. Query strings go to the selected services; JEV receives the question and nominated retrieved records only when explicitly invoked. [Full source discovery guide](SOURCE-DISCOVERY.md).
