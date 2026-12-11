from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, ConfigDict, field_validator
from .science_models import ResearchWorkspace, ScholarlyMeta
from .article_models import ArticleImport


def uid(prefix: str = "") -> str:
    return prefix + uuid4().hex[:12]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Brief(Model):
    audience: str = "Curious, intelligent general readers"
    format: str = "Long-form essay"
    voice: str = "Clear, thoughtful, specific; wit without glibness. No formulaic AI phrasing."
    direction: str = ""
    thesis: str = Field('', max_length=8000)
    stance_policy: Literal['auto', 'preserve', 'explore'] = 'auto'
    rhetorical_force: int = Field(70, ge=0, le=100)
    target_words: int = Field(1800, ge=200, le=20000)
    originality: int = Field(65, ge=0, le=100)
    rigor: int = Field(85, ge=0, le=100)
    genre: str = "Literary speculative fiction"
    pov: str = "Close third person"
    tense: str = "Past"
    canon: str = ""
    avoid: str = "Invented quotations, unsupported certainty, repetitive summaries, generic introductions."
    pinned_nodes: list[str] = Field(default_factory=list)
    excluded_nodes: list[str] = Field(default_factory=list)


class Source(Model):
    id: str
    title: str = Field(max_length=300)
    text: str = Field(max_length=2_000_000)
    kind: str = "text"
    role: Literal["evidence", "canon", "inspiration", "voice"] = "evidence"
    url: str = ""
    author: str = ""
    published: str = ""
    web_description: str = Field("", max_length=1000)
    added: str = Field(default_factory=now)
    enabled: bool = True
    warnings: list[str] = Field(default_factory=list)
    digest: str = ""
    scholarly: ScholarlyMeta | None = None


class Evidence(Model):
    source_id: str
    quote: str = Field(max_length=3000)
    start: int = -1
    end: int = -1
    verified: bool = False  # exact match only; does NOT establish truth


class Node(Model):
    id: str
    label: str = Field(max_length=200)
    kind: str = "concept"
    description: str = Field(default="", max_length=4000)
    evidence: list[Evidence] = Field(default_factory=list)
    status: Literal["sourced", "inferred", "canon", "proposed", "imported"] = "inferred"
    community: int = 0
    source_ids: list[str] = Field(default_factory=list)
    reading_role: str = Field("", max_length=80)


class Edge(Model):
    source_ids: list[str] = Field(default_factory=list)
    id: str = Field(default_factory=lambda: uid("e_"))
    source: str
    target: str
    relation: str = "related_to"
    description: str = Field(default="", max_length=2000)
    evidence: list[Evidence] = Field(default_factory=list)
    status: Literal["sourced", "inferred", "canon", "proposed", "imported"] = "inferred"


class Graph(Model):
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)
    coverage: dict[str, Any] = Field(default_factory=dict)
    engine: str = ""
    built: str = ""
    warnings: list[str] = Field(default_factory=list)


class Angle(Model):
    id: str = Field(default_factory=lambda: uid("a_"))
    title: str
    thesis: str
    hook: str = ""
    why: str = ""
    motif: str = "custom"
    node_ids: list[str] = Field(default_factory=list)
    edge_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    counterargument: str = ""
    scores: dict[str, float] = Field(default_factory=dict)
    decision: str = "unscored"
    score_engine: str = "none"
    score: float | None = None


class Section(Model):
    id: str = Field(default_factory=lambda: uid("sec_"))
    title: str
    purpose: str
    beats: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    node_ids: list[str] = Field(default_factory=list)
    target_words: int = Field(400, ge=50, le=5000)


class Review(Model):
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    issues: list[dict[str, Any]] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    scores: dict[str, Any] = Field(default_factory=dict)
    citation_audit: dict[str, Any] = Field(default_factory=dict)
    verdict: str = "Not reviewed"
    draft_hash: str = ""
    context_hash: str = ""
    authorial_assessment: dict[str, Any] = Field(default_factory=dict)


class VoiceProfile(Model):
    graph: dict[str, Any] = Field(default_factory=dict)
    library_id: str = Field('', pattern=r'^(?:v_[a-f0-9]{12})?$')
    library_version: int = Field(0, ge=0)

    @field_validator('graph')
    @classmethod
    def validate_voice_graph(cls,value):
        if not value:return {}
        from .style_graph import StyleGraph
        return StyleGraph.model_validate(value).model_dump()

    enabled: bool = True
    strength: int = Field(75, ge=0, le=100)
    name: str = Field('My writing voice', max_length=160)
    instructions: str = Field('', max_length=12000)
    sample_ids: list[str] = Field(default_factory=list)
    sample_hash: str = ''
    learned_at: str = ''
    metrics: dict[str, Any] = Field(default_factory=dict)
    observations: list[str] = Field(default_factory=list)


class PolishCandidate(Model):
    mode: str
    original_hash: str
    context_hash: str = ""
    draft: str = Field(max_length=1_000_000)
    created: str = ''
    review: dict[str, Any] = Field(default_factory=dict)
    before: dict[str, Any] = Field(default_factory=dict)
    after: dict[str, Any] = Field(default_factory=dict)
    method: dict[str, Any] = Field(default_factory=dict)
    protected_spans: int = 0
    diff: list[str] = Field(default_factory=list)


class GraphMaterial(Model):
    node_ids: list[str] = Field(default_factory=list, max_length=5000)
    source_ids: list[str] = Field(default_factory=list)
    question: str = Field("", max_length=2000)


class NoteWording(Model):
    node_id: str
    before_title: str
    before_description: str
    title: str = Field(max_length=200)
    description: str = Field(max_length=4000)
    reading_role: str = ""
    passage: Evidence


class Project(Model):
    id: str = Field(default_factory=lambda: uid("p_"))
    title: str = Field(default="Untitled project", min_length=1, max_length=200)
    mode: Literal["nonfiction", "fiction", "science", "polemic"] = "nonfiction"
    created: str = Field(default_factory=now)
    updated: str = Field(default_factory=now)
    version: int = 0
    brief: Brief = Field(default_factory=Brief)
    sources: list[Source] = Field(default_factory=list)
    graph: Graph = Field(default_factory=Graph)
    graph_topic_titles: dict[str, str] = Field(default_factory=dict, max_length=5000)
    article_material: GraphMaterial = Field(default_factory=GraphMaterial)
    note_suggestions: list[NoteWording] = Field(default_factory=list)
    angle_search_coverage: dict[str, int] = Field(default_factory=dict)
    outline_read_source_ids: list[str] | None = None
    angles: list[Angle] = Field(default_factory=list)
    selected_angle: str = ""
    angles_context_hash: str = ""
    outline_context_hash: str = ""
    outline: list[Section] = Field(default_factory=list)
    draft: str = ""
    review: Review = Field(default_factory=Review)
    story_state: dict[str, Any] = Field(default_factory=dict)
    activity: list[dict[str, Any]] = Field(default_factory=list)
    feedback: list[dict[str, Any]] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=lambda: {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reported_cost": 0.0, "unpriced_calls": 0})
    demo: bool = False
    voice_profile: VoiceProfile = Field(default_factory=VoiceProfile)
    polish: PolishCandidate | None = None
    auto_import: bool = True
    system_one: dict[str, Any] = Field(default_factory=dict)
    research: ResearchWorkspace = Field(default_factory=ResearchWorkspace)
    article_import: ArticleImport | None = None

    @field_validator("graph_topic_titles")
    @classmethod
    def validate_graph_topic_titles(cls, value):
        import re
        if any(not re.fullmatch(r"group_[a-z0-9]{1,14}", key) or not 1 <= len(title.strip()) <= 160
               for key, title in value.items()):
            raise ValueError("Invalid graph topic key or title (use 1–160 characters).")
        return {key: title.strip() for key, title in value.items()}


class Settings(Model):
    provider: Literal["openrouter", "openai-compatible", "anthropic", "codex"] = "openrouter"
    base_url: str = "https://openrouter.ai/api/v1"
    model: str = ""
    codex_executable: str = ""
    editor_model: str = ""
    extraction_model: str = ""
    reasoning_effort: str = Field('default', pattern=r'^[a-z][a-z0-9_-]{0,31}$')
    editor_reasoning_effort: str = Field('default', pattern=r'^[a-z][a-z0-9_-]{0,31}$')
    extraction_reasoning_effort: str = Field('default', pattern=r'^[a-z][a-z0-9_-]{0,31}$')
    reasoning_budget_tokens: int = Field(4096, ge=1024, le=128000)
    request_timeout_seconds: int = Field(600, ge=60, le=1800)
    max_output_tokens: int = Field(7000, ge=1000, le=64000)
    context_chars: int = Field(90000, ge=16000, le=1500000)
    jev_provider: Literal["auto", "openrouter", "typesafe", "off"] = "auto"
    jev_model: str = "jev-latest"
    system_one_enabled: bool = True
    system_one_retrieval: bool = True
    system_one_exploration: bool = True
    system_one_fidelity: bool = True
    system_one_learning: bool = True
    system_one_routing: bool = False
    system_one_fast_model: str = Field('', max_length=200)
    system_one_deep_model: str = Field('', max_length=200)
    system_one_fast_effort: str = Field('default', pattern=r'^[a-z][a-z0-9_-]{0,31}$')
    system_one_deep_effort: str = Field('default', pattern=r'^[a-z][a-z0-9_-]{0,31}$')
    graph_engine: Literal["native", "graphify"] = "native"
    graphify_executable: str = ""
    graphify_timeout_seconds: int = Field(1200, ge=10, le=7200)
    graphify_chunk_tokens: int = Field(4000, ge=500, le=16000)
    max_calls: int = Field(80, ge=5, le=500)
    max_candidates: int = Field(30, ge=6, le=80)
    refine: bool = True
    allow_cloud: bool = False
    remember_keys: bool = True
    theme: Literal["dark", "light"] = "dark"
