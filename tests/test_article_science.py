"""Original manuscript citations remain useful in Science exports and checks."""
from io import BytesIO

from docx import Document
import pytest

from graphpaper.apa import bibliography_sources, citation_map, markdown
from graphpaper.article import attach_record, prepare_article
from graphpaper.models import Project
from graphpaper.science import readiness, record_source
from graphpaper.science_export import bibliography, docx_bytes, export_science
from graphpaper.science_models import ResearchAuthor, ResearchPlan, ScholarlyMeta
from graphpaper.scholarly import record


ORIGINAL_REFERENCE = (
    "Smith, A. (2021). A synthetic study of memory retrieval. Fixture Journal. "
    "https://doi.org/10.9999/imported-science"
)
UNRESOLVED_REFERENCE = "Lost, L. (2020). An unresolved original reference. Unidentified Press."


def scientific_record(title="A synthetic study of memory retrieval", doi="10.9999/imported-science", year=2021):
    return record(ScholarlyMeta(
        title=title, authors=[ResearchAuthor(family="Smith", given="Alice")], year=year,
        journal="Fixture Journal", doi=doi, url="https://doi.org/" + doi,
        metadata_sources=["crossref"], content_scope="abstract",
    ), "Synthetic source text for an export regression, not a real scientific result.")


def imported_science(*, numbered=False, plain_heading=False):
    p = Project(mode="science", title="Existing research article")
    citation = "[1]" if numbered else "(Smith, 2021)"
    original_reference = "1. " + ORIGINAL_REFERENCE if numbered else ORIGINAL_REFERENCE
    unresolved_reference = "2. " + UNRESOLVED_REFERENCE if numbered else UNRESOLVED_REFERENCE
    heading = "References" if plain_heading else "## References"
    draft = ("# Existing research article\n\n## Findings\n\n"
             f"The author preserves this paragraph {citation}. An unresolved claim remains (Lost, 2020).\n\n"
             f"{heading}\n\n{original_reference}\n\n{unresolved_reference}")
    prepare_article(p, draft, "ongoing-article.md")
    ref = next(ref for ref in p.article_import.references if "imported-science" in ref.raw)
    attach_record(p, ref, scientific_record(), manual=True)
    p.research.plan = ResearchPlan(
        question="A controlled export check", author_names="Author Example", affiliation="Fixture Institute",
        funding="None", conflicts="None", data_availability="Synthetic material", ethics="Not applicable",
    )
    p.research.abstract = "A synthetic abstract retained for this export check."
    return p, ref.source_id, original_reference, unresolved_reference


@pytest.mark.parametrize("numbered", [False, True])
def test_original_citations_populate_bibtex_ris_and_readiness(numbered):
    p, sid, _, _ = imported_science(numbered=numbered)
    assert [source.id for source in bibliography_sources(p)] == [sid]
    assert sid in citation_map(p)
    assert "10.9999/imported-science" in bibliography(p)
    assert "DO  - 10.9999/imported-science" in bibliography(p, "ris")
    status = readiness(p)
    assert status["cited_source_count"] == status["linked_citation_count"] == 1
    assert not any("No source citations" in issue for issue in status["blockers"])
    assert any("existing article reference" in issue for issue in status["warnings"])


@pytest.mark.parametrize("numbered,plain_heading", [(False, False), (True, False), (False, True)])
def test_markdown_and_word_preserve_original_bibliography_and_unresolved_text(numbered, plain_heading):
    p, _, original, unresolved = imported_science(numbered=numbered, plain_heading=plain_heading)
    saved = p.draft
    md = markdown(p)
    word = Document(BytesIO(docx_bytes(p)))
    text = "\n".join(paragraph.text for paragraph in word.paragraphs)
    for exported in (md, text):
        assert original in exported
        assert unresolved in exported
        assert exported.count("10.9999/imported-science") == 1
        assert "Additional references" not in exported
        assert ("paragraph [1]" if numbered else "paragraph (Smith, 2021)") in exported
    assert sum(paragraph.text == "References" for paragraph in word.paragraphs) == 1
    assert md.count("References") == 1
    assert p.draft == saved


def test_added_source_marker_gets_only_its_missing_reference_in_mixed_export():
    p, old_sid, original, unresolved = imported_science()
    new_record = scientific_record("A newly added synthetic source", "10.9999/new-science", 2025)
    new_record.decision = "include"
    p.research.records.append(new_record)
    new_source = record_source(p, new_record)
    p.draft = p.draft.replace("## References", f"Another paragraph [{new_source.id}]. Existing work also appears [{old_sid}].\n\n## References")
    md = markdown(p)
    word = Document(BytesIO(docx_bytes(p)))
    text = "\n".join(paragraph.text for paragraph in word.paragraphs)
    for exported in (md, text):
        assert original in exported and unresolved in exported
        assert "Another paragraph (Smith, 2025)." in exported
        assert "Existing work also appears (Smith, 2021)." in exported
        assert exported.count("10.9999/imported-science") == 1
        assert exported.count("10.9999/new-science") == 1
        assert exported.count("Additional references") == 1
    assert len(bibliography_sources(p)) == 2
    assert bibliography(p).count("@article{") == 2
    assert bibliography(p, "ris").count("TY  - JOUR") == 2
    assert readiness(p)["linked_citation_count"] == 2
    assert any("mixes original citation text" in warning for warning in readiness(p)["warnings"])


def test_original_reference_is_not_regenerated_when_its_source_is_cited_with_a_new_marker():
    p, sid, _, _ = imported_science()
    p.draft = p.draft.replace("## References", f"A new use of the same source [{sid}].\n\n## References")
    value = markdown(p)
    assert "A new use of the same source (Smith, 2021)." in value
    assert value.count("10.9999/imported-science") == 1
    assert "Additional references" not in value


def test_removed_original_citations_do_not_leak_into_bibliographic_exports():
    p, _, _, _ = imported_science()
    p.draft = "# A replacement manuscript\n\nNo original references remain in this text."
    assert bibliography_sources(p) == []
    assert not bibliography(p).strip()
    assert not bibliography(p, "ris").strip()
    assert readiness(p)["cited_source_count"] == 0
    assert "## References" not in markdown(p)


def test_disabled_linked_source_is_reported_without_erasing_its_original_reference():
    p, sid, original, _ = imported_science()
    next(source for source in p.sources if source.id == sid).enabled = False
    assert bibliography_sources(p) == []
    status = readiness(p)
    assert status["cited_source_count"] == 1 and status["linked_citation_count"] == 0
    assert any(sid in issue and "missing, disabled" in issue for issue in status["blockers"])
    assert original in markdown(p)


def test_import_without_a_retained_bibliography_generates_one_for_its_linked_citation():
    p, _, _, _ = imported_science()
    p.draft = p.draft.split("## References")[0].strip()
    value = markdown(p)
    assert "(Smith, 2021)" in value
    assert value.count("## References") == 1
    assert value.count("10.9999/imported-science") == 1


def test_empty_retained_references_heading_is_filled_without_another_heading():
    p, _, _, _ = imported_science()
    p.draft = p.draft.split("## References")[0] + "## References"
    value = markdown(p)
    word = Document(BytesIO(docx_bytes(p)))
    assert value.count("## References") == 1
    assert "10.9999/imported-science" in value
    assert sum(paragraph.text == "References" for paragraph in word.paragraphs) == 1


def test_bibliography_like_code_block_does_not_suppress_real_references():
    p, _, _, _ = imported_science()
    p.draft = p.draft.split("## References")[0] + "```markdown\n## References\n```"
    value = markdown(p)
    assert "10.9999/imported-science" in value
    assert "```markdown\n## References\n```" in value
    assert "## Additional references" not in value


def test_science_working_package_contains_linked_imported_sources():
    from zipfile import ZipFile
    p, _, original, unresolved = imported_science()
    payload, mime, extension = export_science(p, "research-package")
    assert mime == "application/zip" and extension == ".zip"
    with ZipFile(BytesIO(payload)) as archive:
        assert "10.9999/imported-science" in archive.read("references.bib").decode()
        assert "10.9999/imported-science" in archive.read("references.ris").decode()
        assert original in archive.read("manuscript.md").decode()
        assert unresolved in archive.read("manuscript.md").decode()
