"""Excel/CSV trackers: a named table with typed columns and rows."""

import datetime as dt
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Tracker(TimestampMixin, Base):
    __tablename__ = "trackers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    template_key: Mapped[str] = mapped_column(String(32), default="")
    source_filename: Mapped[str] = mapped_column(String(255), default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    deleted_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    author = relationship("User", foreign_keys=[created_by], lazy="joined")
    columns = relationship("TrackerColumn", cascade="all, delete-orphan", order_by="TrackerColumn.position", lazy="selectin")
    rows = relationship("TrackerRow", cascade="all, delete-orphan", order_by="TrackerRow.position", lazy="selectin")


class TrackerColumn(Base):
    __tablename__ = "tracker_columns"

    id: Mapped[int] = mapped_column(primary_key=True)
    tracker_id: Mapped[int] = mapped_column(ForeignKey("trackers.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    key: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    col_type: Mapped[str] = mapped_column(String(16), default="text")
    options: Mapped[str] = mapped_column(Text, default="[]")  # JSON list, for select columns
    required: Mapped[bool] = mapped_column(default=False)


class TrackerRow(Base):
    __tablename__ = "tracker_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    tracker_id: Mapped[int] = mapped_column(ForeignKey("trackers.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    values: Mapped[str] = mapped_column(Text, default="{}")  # JSON object keyed by column key
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
