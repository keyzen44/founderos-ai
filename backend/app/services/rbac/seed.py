"""Idempotent seeding of roles, permissions and their links."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS, ROLES
from app.models.rbac import Permission, Role


def seed_rbac(db: Session) -> None:
    """Create missing roles/permissions and grant the catalogued permissions to each role.

    Safe to run on every startup: existing rows are left alone and only missing
    records are added. Permissions removed from the catalogue are not deleted.
    """
    existing_perms = {p.code for p in db.scalars(select(Permission))}
    for code, description in PERMISSIONS.items():
        if code not in existing_perms:
            db.add(Permission(code=code, description=description))
    db.flush()

    perms_by_code = {p.code: p for p in db.scalars(select(Permission))}
    roles_by_name = {r.name: r for r in db.scalars(select(Role))}
    for name, description in ROLES.items():
        if name not in roles_by_name:
            role = Role(name=name, description=description)
            db.add(role)
            roles_by_name[name] = role
    db.flush()

    for name, codes in ROLE_PERMISSIONS.items():
        role = roles_by_name[name]
        granted = {p.code for p in role.permissions}
        for code in sorted(codes - granted):
            role.permissions.append(perms_by_code[code])
    db.commit()
