"""Scheduled workflows and their run history."""

import datetime as dt
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Automation(Base):
    """One row per built-in workflow. The catalogue of workflows lives in code; this row holds the settings."""

    __tablename__ = "automations"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    hour: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0-23 UTC, for daily and weekly workflows
    last_run_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AutomationRun(Base):
    __tablename__ = "automation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    automation_id: Mapped[int] = mapped_column(ForeignKey("automations.id", ondelete="CASCADE"), index=True)
    trigger: Mapped[str] = mapped_column(String(16))  # schedule | manual | retry
    status: Mapped[str] = mapped_column(String(16), index=True)  # running | succeeded | failed
    started_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_of_id: Mapped[Optional[int]] = mapped_column(ForeignKey("automation_runs.id", ondelete="SET NULL"), nullable=True)


class SchedulerLease(Base):
    """A short-lived claim on one scheduled job, so only one server process runs it.

    Times are naive UTC, so comparisons behave the same on SQLite and PostgreSQL.
    """

    __tablename__ = "scheduler_leases"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    holder: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=False))
