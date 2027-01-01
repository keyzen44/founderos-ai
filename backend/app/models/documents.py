"""Document studio: documents, version history and the preserved original of any upload."""

import datetime as dt
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.models.base import Base, TimestampMixin


class Document(TimestampMixin, Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    doc_type: Mapped[str] = mapped_column(String(24), default="memo", index=True)
    visibility: Mapped[str] = mapped_column(String(16), default="private")
    content: Mapped[str] = mapped_column(Text, default="")  # light markup: "# " heading, "## " subheading, "- " bullet
    original_filename: Mapped[str] = mapped_column(String(255), default="")
    original_sha256: Mapped[str] = mapped_column(String(64), default="")
    original_bytes: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    deleted_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    released_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    released_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    author = relationship("User", foreign_keys=[created_by], lazy="joined")
    versions = relationship(
        "DocumentVersion", cascade="all, delete-orphan", order_by="DocumentVersion.version_no", lazy="selectin"
    )


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    version_no: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
