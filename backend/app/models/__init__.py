"""SQLAlchemy ORM models.

Import every model module here so Alembic autogenerate and ``Base.metadata``
see the full schema. Domain models are added in Stage 2+.
"""

from app.models.base import Base  # noqa: F401

__all__ = ["Base"]
