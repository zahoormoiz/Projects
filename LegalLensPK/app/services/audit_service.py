"""Audit and activity logging helpers."""
from __future__ import annotations

import json
from typing import Any

from flask import request

from app.extensions import db
from app.models.administration import AuditLog


def record_audit_log(
    action: str,
    entity_type: str,
    entity_id: Any = None,
    user_id: int | None = None,
    details: dict | None = None,
    commit: bool = False,
) -> AuditLog:
    """Create an AuditLog row capturing action, entity, and request IP."""
    ip_addr = None
    try:
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr)
    except RuntimeError:
        ip_addr = None

    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details_json=json.dumps(details or {}),
        ip_address=ip_addr,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
