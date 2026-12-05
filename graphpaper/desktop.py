"""Native desktop entry point. Windows uses Edge WebView2; no public server."""
from __future__ import annotations

import argparse
import logging
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

from .export import export
from .server import create_app
from .storage import data_directory


def server_config(app, **options):
    """Windowed Python has no stdout/stderr. Never configure console formatters."""
    import uvicorn
    return uvicorn.Config(app, log_config=None, **options)


class DesktopBridge:
    """Only explicit methods cross the JavaScript boundary.

    pywebview recursively inspects public attributes. Never attach application
    state or a native Window there: WinForms/COM properties are UI-thread-only
    and their object graphs can recurse indefinitely during API injection.
    """
    __slots__ = ("_store", "_runner", "_window", "_ui_ready", "_close_authorized", "_close_pending")
    def __init__(self, store, runner=None):
        self._store = store
        self._runner = runner
        self._window = None
        self._ui_ready = False
        self._close_authorized = False
        self._close_pending = threading.Event()

    def notify_ready(self):
        self._ui_ready = True
        return True

    def request_close(self):
        """Called by our UI only after its pending saves have completed."""
        active = self._runner and any(j.state in {"queued", "running"} for j in self._runner.jobs.values())
        if active and not self._window.create_confirmation_dialog(
            "AI job running", "Close and cancel this job? An in-flight provider request may still finish and be billed. Saved checkpoints remain available."
        ):
            self._close_pending.clear()
            return {"closed": False}
        self._close_authorized = True
        self._window.destroy()
        return {"closed": True}

    def cancel_close(self):
        """Let the author retry closing after a failed save or declined prompt."""
        self._close_pending.clear()
        return True

    def _on_closing(self):
        """Cancel the initial close immediately; never wait for JS on the UI thread."""
        if self._close_authorized or not self._ui_ready:
            return True
        if not self._close_pending.is_set():
            self._close_pending.set()
            threading.Thread(target=self._ask_ui_to_close, name="graphpaper-close", daemon=True).start()
        return False

    def _ask_ui_to_close(self):
        try:
            # WinForms must first return from FormClosing before a JS dispatch
            # can complete. The worker lets the UI event loop keep pumping.
            self._window.run_js("window.graphpaperRequestClose()")
        except Exception:
            logging.exception("The editor could not confirm its save state")
            try:
                if self._window.create_confirmation_dialog(
                    "Close GraphPaper?", "The editor could not confirm its save state. Close anyway? Unsaved text may be lost."
                ):
                    self._close_authorized = True
                    self._window.destroy()
            finally:
                self._close_pending.clear()

    def save_export(self, project_id: str, kind: str):
        try:
            import webview
            if kind not in {"md", "docx", "pdf", "html", "json", "graph", "bib", "ris", "evidence", "search-log", "research-package", "submission", "voice", "system-one"}:
                return {"error": "Unknown export type"}
            if kind == 'voice':
                from .voice_library import VoiceLibrary
                import json
                v,_ = VoiceLibrary(self._store).get(project_id)
                profile=v.profile.model_copy(deep=True)
                profile.sample_ids=[];profile.sample_hash='';profile.library_id='';profile.library_version=0
                data=json.dumps({'format':'graphpaper-voice-1','profile':profile.model_dump()},ensure_ascii=False,indent=2).encode()
                ext='.json';title=v.profile.name
            else:
                p = self._store.get(project_id)
                if kind == 'system-one':
                    import json
                    from .s1_learning import evaluation_export
                    data=json.dumps(evaluation_export(self._store,p),ensure_ascii=False,indent=2).encode('utf-8')
                    ext='.system-one.json'
                else:
                    data, _, ext = export(p, kind)
                title=p.title
            stem = re.sub(r'[^\w\s.-]', '', title).strip()[:80] or "GraphPaper"
            result = self._window.create_file_dialog(
                webview.FileDialog.SAVE, save_filename=stem + ext,
                file_types=(f"{kind.upper()} files (*{ext})", "All files (*.*)"),
            )
            if not result:
                return {"saved": False}
            filename = result if isinstance(result, str) else result[0]
            path = Path(filename)
            if not path.suffix:
                path = path.with_suffix(ext)
            path.write_bytes(data)
            return {"saved": True}
        except ValueError as error:
            return {"error": str(error)}
        except Exception:
            logging.exception("Export failed")
            return {"error": "Could not save the export. Check the destination and whether the file is open in another application."}


def write_agent_token(root, port):
    """Publish a fresh token inside this user's workspace, with a private file mode."""
    token = secrets.token_urlsafe(32)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=root, delete=False) as temp:
        temporary_path = Path(temp.name)
        temp.write(token)
    try:
        temporary_path.replace(root / f".agent-{port}.token")
    finally:
        temporary_path.unlink(missing_ok=True)
    return token


def run(browser: bool = False, agent_port: int = 0):
    import uvicorn
    root = data_directory()
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(root / "desktop.log"), level=logging.WARNING)
    if not browser:
        from .windows_runtime import prepare
        prepare()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Keep the listener open until handed to uvicorn (no port-selection race).
    try:
        sock.bind(("127.0.0.1", agent_port))
    except OSError as error:
        sock.close()
        raise RuntimeError(f"Could not start GraphPaper on local port {agent_port}. Choose a free port.") from error
    port = sock.getsockname()[1]
    try:
        agent_token = write_agent_token(root, port) if agent_port else None
        app = create_app(root, agent_token=agent_token)
    except BaseException:
        sock.close()
        raise
    config = server_config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(.05)
    if not server.started:
        raise RuntimeError("GraphPaper's local application service could not start.")
    url = f"http://127.0.0.1:{port}/"
    if agent_token:
        url += "?open=" + app.state.token

    def cleanup():
        for job in list(app.state.runner.jobs.values()):
            job.cancel.set()
        app.state.runner.pool.shutdown(wait=False, cancel_futures=True)
        server.should_exit = True
        thread.join(timeout=4)
        sock.close()

    if browser:
        # Optional developer fallback; Windows users normally launch the native window.
        import webbrowser
        webbrowser.open(url)
        try:
            while thread.is_alive():
                time.sleep(.5)
        except KeyboardInterrupt:
            pass
        finally:
            cleanup()
        return
    try:
        import webview
        # Keep CSP strict. run_js below does not use eval; evaluate_js would.
        webview.settings["ALLOW_FILE_URLS"] = False
        webview.settings["ALLOW_DOWNLOADS"] = False
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        bridge = DesktopBridge(app.state.store, app.state.runner)
        window = webview.create_window(
            "GraphPaper — a studio for connected thought", url=url,
            js_api=bridge, width=1440, height=940, min_size=(940, 650),
            background_color="#101714", text_select=True,
        )
        bridge._window = window

        window.events.closing += bridge._on_closing
        webview.start(gui="edgechromium" if sys.platform == "win32" else None, debug=False, private_mode=True)
    finally:
        cleanup()


def self_test(output):
    """Check the frozen backend and bundled UI without claiming to test WebView2."""
    from io import BytesIO
    import json
    import tempfile
    import urllib.request
    from pypdf import PdfReader
    import uvicorn
    from .models import Project, Source
    with tempfile.TemporaryDirectory(prefix="graphpaper-package-test-") as temp:
        app = create_app(Path(temp))
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(server_config(app, log_level="error"))
        t = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        t.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            checks = {}
            for path in ["/health", "/", "/static/app.js", "/static/styles.css", "/static/article.js", "/static/article.css"]:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as r:
                    body = r.read()
                    checks[path] = {"status": r.status, "bytes": len(body)}
            sample = Project(
                draft="A packaging fixture. [S1]",
                sources=[Source(id="S1", title="Reference fixture", text="A local passage.")],
            )
            pdf, _, _ = export(sample, "pdf")
            rendered = PdfReader(BytesIO(pdf)).pages[0].extract_text()
            pdf_ok = "[1] Reference fixture" in rendered
            from .article_documents import extract_article
            from .article import prepare_article
            from docx import Document
            import olefile
            document = Document()
            document.add_heading('Imported package fixture', 0)
            document.add_paragraph('The author can continue this existing article.')
            word_file = BytesIO()
            document.save(word_file)
            text, warnings = extract_article(word_file.getvalue(), 'fixture.docx')
            manuscript = Project()
            prepare_article(manuscript, text, 'fixture.docx', warnings)
            article_ok = bool('The author can continue this existing article.' in manuscript.draft
                              and manuscript.graph.nodes and manuscript.article_import
                              and callable(olefile.OleFileIO))
            http_ok = all(v["status"] == 200 and v["bytes"] > 0 for v in checks.values())
            Path(output).write_text(json.dumps({"ok": http_ok and pdf_ok and article_ok, "checks": checks,
                                               "pdf": pdf_ok, "article_import": article_ok}), encoding="utf-8")
        finally:
            server.should_exit = True
            t.join(timeout=4)
            sock.close()
            app.state.runner.pool.shutdown(wait=True)


def main():
    parser = argparse.ArgumentParser(description="GraphPaper desktop studio")
    parser.add_argument("--browser", action="store_true", help="Developer fallback: open the local studio in a browser")
    parser.add_argument("--agent-port", type=int, default=0, metavar="PORT",
                        help="Use a fixed loopback port for a trusted local agent")
    parser.add_argument("--self-test", metavar="OUTPUT_JSON", help="Packaging check: backend/assets only; no AI calls")
    args = parser.parse_args()
    if not 0 <= args.agent_port <= 65535:
        parser.error("--agent-port must be between 1 and 65535 (0 chooses a port automatically)")
    if args.self_test:
        self_test(args.self_test)
        return
    from .windows_runtime import RepairDeclined, startup_advice
    try:
        run(args.browser, args.agent_port)
    except RepairDeclined:
        return
    except Exception as e:
        logging.exception("GraphPaper could not start")
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk(); root.withdraw()
            messagebox.showerror("GraphPaper could not open", f"{e}\n\n{startup_advice(e)}\nDetails: {data_directory() / 'desktop.log'}")
            root.destroy()
        except Exception:
            print(f"GraphPaper could not start: {e}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
