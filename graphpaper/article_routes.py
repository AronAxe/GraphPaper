"""Version-checked article import and reference-review endpoints."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import File, Form, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from .article import attach_record, article_title, prepare_article, refresh_article_graph
from .ingest import MAX_BYTES
from .models import Project, Review
from .science import mark_changed
from .storage import Conflict


def install(app, store, runner):
    def project(pid, version):
        if runner.active(pid):
            raise ValueError("Wait for the current job before changing the imported article.")
        p = store.get(pid)
        if type(version) is not int or p.version != version:
            raise Conflict("The project changed. Refresh before importing or reviewing article references; your newer work is intact.")
        return p

    async def read_article(file):
        from .article_documents import extract_article
        try:
            data = await file.read(MAX_BYTES + 1)
        finally:
            await file.close()
        filename = Path((file.filename or "article.md").replace("\\", "/")).name[:300]
        text, warnings = await run_in_threadpool(extract_article, data, filename)
        return data, filename, text, warnings

    def start(p, resolve_sources, fetch_fulltext, build_graph):
        if not build_graph and (not resolve_sources or not p.article_import.references):
            return None
        return runner.start(p.id, "article-resolve", json.dumps({"fetch_fulltext": fetch_fulltext,
                            "lookup_sources": resolve_sources, "build_graph": build_graph}),
                            expected_version=p.version).public()

    @app.post("/api/article/file")
    async def new_article(file: UploadFile = File(...), title: str = Form(""),
                          mode: str = Form("nonfiction"), resolve_sources: bool = Form(True),
                          fetch_fulltext: bool = Form(False), build_graph: bool = Form(False)):
        data, filename, text, warnings = await read_article(file)
        p = Project(title=title.strip()[:200] or article_title(text, filename), mode=mode)
        if mode == "polemic":
            p.brief.format, p.brief.stance_policy = "Polemic / argumentative essay", "preserve"
        elif mode == "science":
            p.brief.format, p.brief.audience = "APA scientific manuscript", "Scientific journal reviewers and researchers"
        elif mode == "fiction":
            p.brief.format = "Story / manuscript"
        p.brief.target_words = max(200, min(20000, len(text.split())))
        source = await run_in_threadpool(prepare_article, p, text, filename, warnings)
        # Validate and retain original bytes before making a new project visible.
        await run_in_threadpool(app.state.folders.original, p, source, data, p.article_import.id + '-' + filename)
        with runner.lock, store.lock:
            store.create(p)
            store.snapshot(p, "Imported original article")
            job = start(p, resolve_sources, fetch_fulltext, build_graph)
        return {"project": p, "job": job}

    @app.post("/api/projects/{pid}/article/file")
    async def existing_article(pid: str, file: UploadFile = File(...), version: int = Form(...),
                               replace_draft: bool = Form(False), resolve_sources: bool = Form(True),
                               fetch_fulltext: bool = Form(False), build_graph: bool = Form(False)):
        # Check before parsing and again before committing a potentially large file.
        with runner.lock, store.lock:
            p = project(pid, version)
            if p.draft.strip() and not replace_draft:
                raise ValueError("This project already has a draft. Choose to replace it, keeping the previous draft in Versions, or import into a new project.")
        data, filename, text, warnings = await read_article(file)
        source = await run_in_threadpool(prepare_article, p, text, filename, warnings)
        with runner.lock, store.lock:
            previous = project(pid, version)
            app.state.folders.original(p, source, data, p.article_import.id + '-' + filename)
            store.snapshot(previous, "Before article import")
            store.save(p, version)
            store.snapshot(p, "Imported original article")
            job = start(p, resolve_sources, fetch_fulltext, build_graph)
        return {"project": p, "job": job}

    @app.get("/api/projects/{pid}/article")
    def get_article(pid: str):
        return store.get(pid).article_import

    @app.post("/api/projects/{pid}/article/resolve")
    async def resolve(pid: str, request: Request):
        raw = await request.json()
        if not isinstance(raw, dict) or type(raw.get("fetch_fulltext", False)) is not bool:
            raise ValueError("Choose whether to retrieve accessible full text.")
        with runner.lock, store.lock:
            p = project(pid, raw.get("version"))
            if not p.article_import:
                raise ValueError("Import an article first.")
            return runner.start(pid, "article-resolve", json.dumps({"fetch_fulltext": raw.get("fetch_fulltext", False)}),
                                expected_version=p.version).public()

    @app.post("/api/projects/{pid}/article/references/{rid}")
    async def reference_action(pid: str, rid: str, request: Request):
        raw = await request.json()
        if not isinstance(raw, dict):
            raise ValueError("Expected a reference action.")
        with runner.lock, store.lock:
            p = project(pid, raw.get("version"))
            ref = next((r for r in p.article_import.references if r.id == rid), None) if p.article_import else None
            if not ref:
                raise KeyError(rid)
            action = raw.get("action")
            if action == "select":
                record = next((r for r in ref.candidates if r.id == raw.get("record_id")), None)
                if not record:
                    raise ValueError("Select one of the returned candidate records.")
                attach_record(p, ref, record, manual=True)
            elif action == "link":
                source = next((s for s in p.sources if s.id == raw.get("source_id") and s.enabled and s.role == "evidence"), None)
                if not source or (source.scholarly and source.scholarly.retracted):
                    raise ValueError("Choose an enabled evidence source that is not flagged retracted.")
                if any(r.source_id == source.id and (r.decision == 'exclude' or r.metadata.retracted) for r in p.research.records):
                    raise ValueError("This source is excluded or flagged retracted in Research. Review its screening decision before linking it.")
                ref.source_id, ref.status, ref.match_method = source.id, "manual", "author_linked"
                ref.record_id = next((r.id for r in p.research.records if r.source_id == source.id), "")
                ref.reason = "Linked to an existing source by the author."
            elif action == "ignore":
                ref.status, ref.reason = "ignored", "Excluded from article reference matching by the author."
                ref.source_id = ref.record_id = ""
            elif action == "retry":
                ref.status, ref.reason = "pending", "Ready for another reference lookup."
                ref.source_id = ref.record_id = ""
            else:
                raise ValueError("Unknown reference action.")
            p.review = Review()
            mark_changed(p)
            refresh_article_graph(p)
            return store.save(p, p.version)
