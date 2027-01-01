"""Presentations: decks made of typed slides. Content is stored exactly as entered."""

import datetime as dt
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Presentation(TimestampMixin, Base):
    __tablename__ = "presentations"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subtitle: Mapped[str] = mapped_column(String(200), default="")
    theme: Mapped[str] = mapped_column(String(16), default="ink")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    deleted_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    author = relationship("User", foreign_keys=[created_by], lazy="joined")
    slides = relationship("Slide", cascade="all, delete-orphan", order_by="Slide.position", lazy="selectin")


class Slide(Base):
    __tablename__ = "slides"

    id: Mapped[int] = mapped_column(primary_key=True)
    presentation_id: Mapped[int] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    bullets: Mapped[str] = mapped_column(Text, default="[]")  # JSON list of strings
    table: Mapped[str] = mapped_column(Text, default="")  # JSON {"headers": [...], "rows": [[...]]}
    chart: Mapped[str] = mapped_column(Text, default="")  # JSON {"title": str, "labels": [...], "values": [...]}
