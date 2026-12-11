"""Exercise manuscript import through the real UI with deterministic source lookups.

No scholarly service or writing model is contacted. Document extraction, citation
detection, graph construction, HTTP routes, persistence and UI are the real app.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
import uvicorn

from graphpaper.models import Settings
from graphpaper.science_models import ResearchAuthor, ScholarlyMeta
from graphpaper.scholarly import record, stamp
from graphpaper.server import create_app
from scripts.ui_capture import capture
from scripts.graph_map_ui_checks import wait_graph
from tests.conftest import ScriptedClients


MANUSCRIPT = """# A manuscript already in progress

The author keeps this exact paragraph [1]. Another claim cites [2]. The final source is [3].

## Discussion

Keep this question open: what do the sources actually establish?

## References

1. Smith, A. (2023). Synthetic memory and recall study. Fixture Journal. https://doi.org/10.9999/article-alpha
2. Jones, B. (2024). Synthetic ambiguous reference. Fixture Journal.
3. Brown, C. (2022). Synthetic unavailable reference. https://doi.org/10.9999/article-unavailable"""


def fixture_record(suffix, title, year=2023):
    return record(ScholarlyMeta(
        title=title, authors=[ResearchAuthor(family="Example", given="Alex")], year=year,
        journal="Synthetic fixture journal", doi="10.9999/article-" + suffix,
        url="https://example.org/article-fixture/" + suffix,
        metadata_sources=["crossref"], retrieved_at=stamp(), content_scope="abstract",
    ), "This is a synthetic abstract for UI validation, not a real scientific finding.")


class ArticleScholar:
    def __init__(self, *_args, **_kwargs):
        pass

    def search(self, *_args, **_kwargs):
        raise AssertionError("This browser test must not make live scholarly searches.")

    def fulltext(self, *_args, **_kwargs):
        raise AssertionError("Full-text retrieval was not selected in this browser test.")


class ArticleClients(ScriptedClients):
    scholarly_factory = ArticleScholar
    writer_calls = 0

    def complete(self, *_args, **_kwargs):
        type(self).writer_calls += 1
        raise AssertionError("Article import and reference lookup must not invoke a writing model.")

    def decide(self, *_args, **_kwargs):
        raise AssertionError("Article import and reference lookup must not invoke JEV.")


class FixtureResolver:
    retry_available = False
    calls = []

    @classmethod
    def resolve(cls, reference, _net, _store=None):
        ref = reference.model_copy(deep=True)
        cls.calls.append(ref.raw)
        ref.match_method = "controlled_browser_fixture"
        if "ambiguous" in ref.raw:
            ref.status = "ambiguous"
            ref.reason = "Two synthetic candidates require author selection."
            ref.candidates = [
                fixture_record("ambiguous-a", "Synthetic candidate A: a similarly titled work", 2024),
                fixture_record("ambiguous-b", "Synthetic candidate B: the intended source", 2024),
            ]
        elif "unavailable" in ref.raw and not cls.retry_available:
            ref.status = "unavailable"
            ref.reason = "Controlled fixture: the reference service is temporarily unavailable."
        else:
            suffix = "unavailable" if "unavailable" in ref.raw else "alpha"
            ref.status = "matched"
            ref.reason = "Exact identifier matched in the controlled browser fixture."
            ref.candidates = [fixture_record(suffix, "Synthetic matched article: " + suffix)]
        return ref, [{"database": "fixture", "status": "failed" if ref.status == "unavailable" else "ok",
                      "query": ref.raw, "searched_at": stamp(), "live": False}]


def wait_job(page, previous_job_id):
    page.wait_for_function(
        "previousId => state.job?.action === 'article-resolve' && state.job.id !== previousId && !['queued','running'].includes(state.job.state)",
        arg=previous_job_id,
    )
    value = page.evaluate("() => ({id:state.job.id,state:state.job.state,error:state.job.error})")
    assert value["id"] != previous_job_id and value["state"] == "completed", value
    page.wait_for_function("() => !busy() && !!document.querySelector('.article-entry [data-action=article-import]:not(:disabled)')")


def upload(page, name, content, mime="text/markdown"):
    page.locator("#article-file").set_input_files({"name": name, "mimeType": mime, "buffer": content})
    expect(page.locator("#article-selected-file")).to_contain_text(name)
    expect(page.locator('[data-action="article-submit"]')).to_be_enabled()


def run_checks(page, client, out, check, base_url):
    page.goto(base_url)
    page.wait_for_selector(".welcome")
    page.get_by_role("button", name="Import an article", exact=True).click()
    expect(page.locator("#article-new-fields")).to_be_visible()
    expect(page.locator("#article-resolve")).to_be_checked()
    expect(page.locator("#article-fulltext")).not_to_be_checked()
    expect(page.locator("#article-build-graph")).not_to_be_checked()
    expect(page.locator("#article-build-graph")).to_be_disabled()
    upload(page, "broken.pdf", b"This is not a PDF", "application/pdf")
    page.get_by_role("button", name="Import article", exact=True).click()
    expect(page.locator("#modal-status")).to_have_class("modal-status error-inline")
    assert client.get("/api/bootstrap").json()["projects"] == []
    assert page.evaluate("() => state.p") is None
    check("A malformed upload leaves no empty project and preserves the welcome screen")

    upload(page, "article-in-progress.md", MANUSCRIPT.encode())
    page.locator("#article-title").fill("Continue an existing article")
    capture(page, out / "import-dialog-dark.png")
    previous_job_id = page.evaluate("() => state.job?.id ?? null")
    page.get_by_role("button", name="Import article", exact=True).click()
    page.wait_for_selector("#manuscript")
    wait_job(page, previous_job_id)
    pid = page.evaluate("() => state.p.id")
    base = "/api/projects/" + pid
    expect(page.locator("#manuscript")).to_have_value(MANUSCRIPT)
    project = client.get(base).json()
    assert len(project["article_import"]["references"]) == 3
    assert {ref["status"] for ref in project["article_import"]["references"]} == {"matched", "ambiguous", "unavailable"}
    assert len(project["sources"]) == 2
    assert project["sources"][0]["role"] == "inspiration"
    assert project["graph"]["nodes"] and project["graph"]["edges"]
    assert project["outline"]
    assert page.evaluate("() => state.job.usage.calls") == 0
    check("Homepage import keeps the complete draft, makes its graph and outline, and resolves sources without an AI connection")
    capture(page, out / "imported-draft-dark.png")

    page.locator('.article-entry [data-action="article-references"]').click()
    expect(page.locator(".article-reference-row")).to_have_count(3)
    page.locator("#article-ref-filter").select_option("attention")
    expect(page.locator(".article-reference-row")).to_have_count(2)
    page.locator("#article-ref-query").fill("unavailable")
    expect(page.locator(".article-reference-row")).to_have_count(1)
    expect(page.locator(".article-reference-row")).to_contain_text("Lookup unavailable")
    page.locator("#article-ref-query").fill("")
    page.locator("#article-ref-filter").select_option("all")
    capture(page, out / "citation-review-dark.png")
    check("Citation review distinguishes matches, ambiguous references and unavailable lookups, with working filters")

    ambiguous = page.locator(".article-reference-row").filter(has_text="Synthetic ambiguous reference")
    ambiguous.get_by_role("button", name="Review reference", exact=True).click()
    expect(page.locator(".article-candidate")).to_have_count(2)
    intended = page.locator(".article-candidate").filter(has_text="Synthetic candidate B: the intended source")
    intended.get_by_role("button", name="Use this match", exact=True).click()
    expect(page.locator(".article-current-match")).to_contain_text("Synthetic candidate B")
    project = client.get(base).json()
    selected = next(ref for ref in project["article_import"]["references"] if "ambiguous" in ref["raw"])
    assert selected["status"] == "manual"
    assert project["draft"] == MANUSCRIPT
    selected_source = selected["source_id"]
    before_sources = len(project["sources"])
    page.locator("#article-existing-source").select_option(selected_source)
    before_link_version = page.evaluate("() => state.p.version")
    page.get_by_role("button", name="Link this source", exact=True).click()
    # This match is already visible; wait for the link response before navigating away.
    page.wait_for_function("version => state.p.version > version", arg=before_link_version)
    expect(page.locator(".article-current-match")).to_contain_text("Synthetic candidate B")
    assert len(client.get(base).json()["sources"]) == before_sources
    check("An author can select the intended candidate or link an existing source without rewriting prose or duplicating it")

    page.get_by_role("button", name="All references", exact=True).click()
    unavailable = page.locator(".article-reference-row").filter(has_text="Synthetic unavailable reference")
    unavailable.get_by_role("button", name="Review reference", exact=True).click()
    FixtureResolver.retry_available = True
    previous_job_id = page.evaluate("() => state.job?.id ?? null")
    page.get_by_role("button", name="Retry lookup", exact=True).click()
    wait_job(page, previous_job_id)
    page.locator('.article-entry [data-action="article-references"]').click()
    expect(page.locator(".article-reference-row")).to_have_count(3)
    project = client.get(base).json()
    assert all(ref["status"] in {"matched", "manual"} for ref in project["article_import"]["references"])
    previous_count = len(project["sources"])
    previous_job_id = page.evaluate("() => state.job?.id ?? null")
    page.get_by_role("button", name="Look up references", exact=True).click()
    wait_job(page, previous_job_id)
    assert len(client.get(base).json()["sources"]) == previous_count
    assert client.get(base).json()["draft"] == MANUSCRIPT
    check("Retry recovers a failed source, while repeat lookup reuses linked records and preserves the draft")

    page.locator('.article-entry [data-action="tab"][data-tab="graph"]').click()
    wait_graph(page)
    expect(page.locator(".article-graph-note")).to_contain_text("3 matched")
    capture(page, out / "article-graph-dark.png")
    page.locator('.nav-link[data-tab="write"]').click()
    page.locator('.article-entry [data-action="article-import"]').click()
    expect(page.locator("#article-replace-field")).to_be_visible()
    expect(page.locator("#article-new-fields")).not_to_be_visible()
    replacement = "# A continued draft\n\nThe imported replacement is also preserved exactly."
    upload(page, "continued.md", replacement.encode())
    page.locator('[data-action="article-submit"]').click()
    expect(page.locator("#modal-status")).to_contain_text("confirm replacing")
    assert client.get(base).json()["draft"] == MANUSCRIPT
    page.locator("#article-replace").check()
    page.locator('[data-action="article-submit"]').click()
    expect(page.locator(".modal")).to_have_count(0)
    expect(page.locator("#manuscript")).to_have_value(replacement)
    versions = client.get(base + "/revisions").json()
    assert any(value["draft"] == MANUSCRIPT for value in versions)
    check("Replacing a draft requires an explicit selection and preserves the earlier manuscript in Versions")

    changed = replacement + "\n\nThe author can keep editing here."
    page.locator("#manuscript").fill(changed)
    page.keyboard.press("Control+s")
    page.wait_for_function("() => !Object.keys(pending).length && state.save === 'Saved locally'")
    assert client.get(base).json()["draft"] == changed
    page.locator('.nav-link[data-tab="sources"]').click()
    expect(page.locator('.article-entry [data-action="article-import"]')).to_be_visible()
    page.locator('.article-entry [data-action="article-import"]').click()
    page.locator("#article-destination").select_option("new")
    expect(page.locator("#article-new-fields")).to_be_visible()
    expect(page.locator("#article-replace-field")).not_to_be_visible()
    before_projects = len(client.get("/api/bootstrap").json()["projects"])
    upload(page, "broken.docx", b"not a Word archive", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    page.locator('[data-action="article-submit"]').click()
    expect(page.locator("#modal-status")).to_have_class("modal-status error-inline")
    assert len(client.get("/api/bootstrap").json()["projects"]) == before_projects
    assert client.get(base).json()["draft"] == changed
    assert page.evaluate("() => state.p.id") == pid
    check("The imported draft remains editable; failed new-project import preserves both the current draft and project selection")

    upload(page, "science-draft.md", b"# Existing scientific article\n\nA source-free draft for a controlled UI test.")
    page.locator("#article-mode").select_option("science")
    page.locator("#article-resolve").uncheck()
    expect(page.locator("#article-fulltext")).to_be_disabled()
    page.locator('[data-action="article-submit"]').click()
    expect(page.locator(".modal")).to_have_count(0)
    expect(page.locator("#manuscript")).to_contain_text("Existing scientific article")
    assert page.evaluate("() => state.p.mode") == "science"
    assert page.evaluate("() => state.job") is None
    assert ArticleClients.writer_calls == 0
    page.set_viewport_size({"width": 1000, "height": 850})
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 1000
    page.locator('[data-action="theme"]').first.click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    capture(page, out / "imported-draft-light.png")
    page.locator('.article-entry [data-action="article-import"]').click()
    upload(page, "preview.md", MANUSCRIPT.encode())
    capture(page, out / "import-dialog-light.png")
    ids = page.locator("[id]").evaluate_all("elements => elements.map(el => el.id)")
    assert len(ids) == len(set(ids))
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 1000
    check("Local-only import works in Science; draft and import controls fit a smaller window in dark and light themes")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "test-results/article-import-ui"))
    parser.add_argument("--chromium", help="Optional Chromium executable")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {"mode": "real HTTP browser", "live_models": False, "live_databases": False,
              "checks": [], "page_errors": [], "ok": False}

    def check(label):
        report["checks"].append(label)
        print("PASS", label, flush=True)

    FixtureResolver.retry_available = False
    FixtureResolver.calls = []
    ArticleClients.writer_calls = 0
    with tempfile.TemporaryDirectory(prefix="GraphPaper-article-import-") as temp:
        app = create_app(Path(temp))
        app.state.runner.clients_factory = ArticleClients
        app.state.store.set_settings(Settings(model="", allow_cloud=False, jev_provider="off", remember_keys=False).model_dump())
        client = TestClient(app)
        client.get("/")
        client.headers["X-GraphPaper"] = "1"
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        with patch("graphpaper.article_references.resolve_reference", FixtureResolver.resolve), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, executable_path=args.chromium)
            page = browser.new_page(viewport={"width": 1440, "height": 1040})
            page.set_default_timeout(12000)
            page.on("pageerror", lambda error: report["page_errors"].append(str(error)))
            try:
                run_checks(page, client, out, check, f"http://127.0.0.1:{port}/")
                assert not report["page_errors"], report["page_errors"]
                report["ok"] = True
            except Exception:
                report["error"] = traceback.format_exc()
                page.screenshot(path=str(out / "failure.png"), full_page=True)
                raise
            finally:
                (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
                browser.close()
                server.should_exit = True
                thread.join(timeout=5)
                sock.close()
                client.close()
                app.state.runner.pool.shutdown(wait=True, cancel_futures=True)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
