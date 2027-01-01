"""Research reports, their sources, and a history of research requests."""

import datetime as dt
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ResearchReport(TimestampMixin, Base):
    __tablename__ = "research_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(24), default="general")
    query: Mapped[str] = mapped_column(String(500), default="")
    depth: Mapped[str] = mapped_column(String(16), default="standard")
    source_count: Mapped[int] = mapped_column(default=5)
    report_format: Mapped[str] = mapped_column(String(16), default="report")
    body: Mapped[str] = mapped_column(Text, default="")  # light markup, same as documents
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    deleted_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    author = relationship("User", foreign_keys=[created_by], lazy="joined")
    sources = relationship(
        "ResearchSource", cascade="all, delete-orphan", order_by="ResearchSource.position", lazy="selectin"
    )
    runs = relationship(
        "ResearchRun", cascade="all, delete-orphan", order_by="ResearchRun.id.desc()", lazy="selectin"
    )


class ResearchSource(Base):
    __tablename__ = "research_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("research_reports.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(2000))
    publisher: Mapped[str] = mapped_column(String(120), default="")
    published_on: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD as entered, may be blank
    verification: Mapped[str] = mapped_column(String(16), default="unverified")
    notes: Mapped[str] = mapped_column(String(500), default="")


class ResearchRun(Base):
    __tablename__ = "research_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("research_reports.id", ondelete="CASCADE"), index=True)
    query: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
