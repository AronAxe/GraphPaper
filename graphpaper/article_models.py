"""Persistent manuscript import and citation-resolution provenance."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .science_models import ResearchRecord


class ArticleModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ArticleMention(ArticleModel):
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    text: str = Field(max_length=6000)


class ArticleReference(ArticleModel):
    id: str = Field(max_length=80)
    raw: str = Field(max_length=6000)
    label: str = Field("", max_length=200)
    title: str = Field("", max_length=2000)
    authors: list[str] = Field(default_factory=list, max_length=100)
    year: int | None = Field(None, ge=1400, le=2200)
    doi: str = Field("", max_length=300)
    pmid: str = Field("", max_length=40)
    pmcid: str = Field("", max_length=40)
    arxiv_id: str = Field("", max_length=100)
    url: str = Field("", max_length=2000)
    mentions: list[ArticleMention] = Field(default_factory=list, max_length=2000)
    status: Literal["pending", "matched", "ambiguous", "not_found", "unavailable", "manual", "ignored"] = "pending"
    candidates: list[ResearchRecord] = Field(default_factory=list, max_length=5)
    source_id: str = Field("", max_length=80)
    record_id: str = Field("", max_length=80)
    match_method: str = Field("", max_length=200)
    reason: str = Field("", max_length=2000)
    warnings: list[str] = Field(default_factory=list, max_length=50)


class ArticleImport(ArticleModel):
    id: str = Field(max_length=80)
    filename: str = Field(max_length=300)
    source_id: str = Field(max_length=80)
    imported_at: str
    original_hash: str = Field(max_length=100)
    references: list[ArticleReference] = Field(default_factory=list, max_length=500)
    warnings: list[str] = Field(default_factory=list, max_length=100)
    lookup_completed_at: str = ""
    graph_node_ids: list[str] = Field(default_factory=list)
    graph_edge_ids: list[str] = Field(default_factory=list)
    lookup_log: list[dict] = Field(default_factory=list, max_length=1500)
