"""Source-grounded reading notes and reviewable wording changes."""
from __future__ import annotations

import json
from collections import defaultdict

from .ingest import chunks
from .models import Evidence, NoteWording
from .editorial import FACTUAL_BOUNDARY

ROLES = ("Author’s argument", "Reported finding", "Example", "Open question", "Interpretation", "Story detail")
STRUCTURAL = {"source", "document", "article", "paper", "reference", "section", "manuscript", "unresolved_reference"}
NOTE_STYLE = (
    "Write reading notes for someone who has never seen the source. A title names the specific actor "
    "and what they claim, found, did or asked, in ordinary language. Preserve the source language. "
    "Avoid keyword piles and labels for writing devices, captions, menus or tables of contents. "
    "For an entity, retain its proper name and explain its role. Keep a published work's original title. "
    "In the description, write two or three complete sentences explaining one point, who makes it, "
    "and the example, observation or reasoning that makes it matter. Attribute an author's argument "
    "and distinguish it from a reported result. Preserve uncertainty and the direction of the claim. "
    "Keep quotations separate from paraphrases. For relationships describe specifically how the "
    "source idea supports, challenges, explains or otherwise bears on the target."
)


def note_sources(project, node_ids):
    """Keep provenance even on older graphs that recorded it only on an incident link."""
    ids = set(node_ids)
    found = {n.id: set(n.source_ids) | {v.source_id for v in n.evidence}
             for n in project.graph.nodes if n.id in ids}
    for edge in project.graph.edges:
        for ident in (edge.source, edge.target):
            if ident in found:
                found[ident].update(edge.source_ids)
                found[ident].update(v.source_id for v in edge.evidence)
    return found


def propose_wording(project, clients, job, instruction):
    request = json.loads(instruction)
    if not isinstance(request, dict) or set(request) != {"node_ids"}:
        raise ValueError("Choose the notes to review.")
    ids = request["node_ids"]
    if not isinstance(ids, list) or not 1 <= len(ids) <= 12 or not all(isinstance(i, str) for i in ids):
        raise ValueError("Review up to twelve notes per batch.")
    nodes = {n.id: n for n in project.graph.nodes if n.id in ids and n.kind.lower() not in STRUCTURAL}
    sources = {s.id: s for s in project.sources if s.enabled and s.role != "voice"
               and not (s.scholarly and s.scholarly.content_scope == "metadata")}
    linked = note_sources(project, nodes)
    by_source = defaultdict(list)
    for node in nodes.values():
        for sid in sorted(linked[node.id] & sources.keys()):
            by_source[sid].append(node)
    if not by_source:
        raise ValueError("These notes have no linked source text to check. You can edit their wording directly.")
    choices = {}
    system = FACTUAL_BOUNDARY + "\n" + NOTE_STYLE
    for sid, members in by_source.items():
        source = sources[sid]
        task = {"task": "Improve these saved notes using only the supplied source passage. "
                "Keep each note about its original idea. Skip unrelated notes or notes this passage cannot explain. "
                "Each suggestion must quote an exact, substantive passage that supports the new wording.",
                "source_id": sid, "source_title": source.title, "author": source.author,
                "notes": [{"id": n.id, "title": n.label, "description": n.description} for n in members],
                "schema": {"suggestions": [{"id": "given note ID", "title": "Plain-language title",
                           "description": "Two or three sentences", "reading_role": "one of " + ", ".join(ROLES),
                           "quote": "verbatim source passage"}]}}
        prefix = json.dumps(task, ensure_ascii=False) + "\nSOURCE PASSAGE\n"
        room = clients.settings.context_chars - len(system) - len(prefix) - 128
        if room < 1200:
            raise ValueError("This wording batch exceeds the model context. Select fewer notes or increase the context setting.")
        for start, end, passage in chunks(source.text, min(42000, room), 160):
            job.note(f"Reading {source.title} for {len(members)} notes.")
            result = clients.complete(system, prefix + passage, role="extraction", json_mode=True)
            for item in result.get("suggestions", []):
                if not isinstance(item, dict):
                    continue
                node = nodes.get(item.get("id")) if isinstance(item.get("id"), str) else None
                if node is None or sid not in linked[node.id]:
                    continue
                title, desc, quote, role = (item.get(k) for k in ("title", "description", "quote", "reading_role"))
                if not all(isinstance(v, str) and v.strip() for v in (title, desc, quote)) or role not in ROLES:
                    continue
                if len(title) > 200 or len(desc) > 4000 or not 15 <= len(quote) <= 3000:
                    continue
                pos = source.text.find(quote, start, end)
                if pos < 0:
                    continue
                # Prefer the source passage previously anchored to this particular note.
                anchored = any(v.verified and v.source_id == sid and (quote in v.quote or v.quote in quote)
                               for v in node.evidence if v.quote)
                if node.id in choices and (choices[node.id][0] or not anchored):
                    continue
                suggestion = NoteWording(node_id=node.id, before_title=node.label, before_description=node.description,
                                         title=title.strip(), description=desc.strip(), reading_role=role,
                                         passage=Evidence(source_id=sid, quote=quote, start=pos, end=pos+len(quote), verified=True))
                choices[node.id] = (anchored, suggestion)
    retained = [row for row in project.note_suggestions if row.node_id not in ids]
    project.note_suggestions = retained + [row for _, row in choices.values()]
    job.note(f"{len(choices)} of {len(ids)} notes have a source-backed suggestion ready to compare.", 95)
