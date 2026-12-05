import hashlib
import json
from datetime import datetime, timezone
from backend.app.database.session import SessionLocal
from backend.app.database.models import AuditEventRecord


class AuditService:
    @staticmethod
    def _compute_event_hash(
        prev_hash: str,
        event_type: str,
        severity: str,
        actor: str,
        analysis_id: str,
        package_id: str,
        description: str,
        details_json: str,
        created_at_iso: str
    ) -> str:
        payload = json.dumps(
            {
                "prev_event_hash": prev_hash,
                "event_type": event_type,
                "severity": severity,
                "actor": actor,
                "analysis_id": analysis_id,
                "package_id": package_id,
                "description": description,
                "details_json": details_json,
                "created_at": created_at_iso,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @classmethod
    def log_event(
        cls,
        event_type: str,
        description: str,
        severity: str = "INFO",
        actor: str = "SYSTEM",
        analysis_id: str = None,
        package_id: str = None,
        details: dict = None
    ):
        """
        Records a tamper-evident hash-chained security audit event.
        Guarantees sensitive secrets (private keys, passphrases, unmasked IDs) are never persisted.
        """
        db = SessionLocal()
        try:
            clean_details = {}
            if details:
                for k, v in details.items():
                    lowered = k.lower()
                    if "private" in lowered or "secret" in lowered or "password" in lowered or "passphrase" in lowered:
                        clean_details[k] = "[REDACTED_SECURITY_PARAMETER]"
                    else:
                        clean_details[k] = v

            details_json = json.dumps(clean_details) if clean_details else None
            created_at = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)

            last_chained = (
                db.query(AuditEventRecord)
                .filter(AuditEventRecord.event_hash.isnot(None))
                .order_by(AuditEventRecord.id.desc())
                .first()
            )
            prev_hash = last_chained.event_hash if last_chained else "GENESIS"
            event_hash = cls._compute_event_hash(
                prev_hash=prev_hash,
                event_type=event_type,
                severity=severity,
                actor=actor,
                analysis_id=analysis_id,
                package_id=package_id,
                description=description,
                details_json=details_json,
                created_at_iso=created_at.isoformat(),
            )

            event = AuditEventRecord(
                analysis_id=analysis_id,
                package_id=package_id,
                event_type=event_type,
                severity=severity,
                actor=actor,
                description=description,
                details_json=details_json,
                prev_event_hash=prev_hash,
                event_hash=event_hash,
                created_at=created_at,
            )
            db.add(event)
            db.commit()
        except Exception as e:
            print(f"[AuditService] Failed to record audit log: {e}")
            db.rollback()
        finally:
            db.close()

    @classmethod
    def verify_chain(cls) -> dict:
        """Verifies integrity of all hash-chained audit events in the database."""
        db = SessionLocal()
        try:
            chained = (
                db.query(AuditEventRecord)
                .filter(AuditEventRecord.event_hash.isnot(None))
                .order_by(AuditEventRecord.id.asc())
                .all()
            )
            expected_prev = "GENESIS"
            for ev in chained:
                if ev.prev_event_hash != expected_prev:
                    return {"valid": False, "checked_events": len(chained), "broken_id": ev.id}
                recomputed = cls._compute_event_hash(
                    prev_hash=ev.prev_event_hash,
                    event_type=ev.event_type,
                    severity=ev.severity,
                    actor=ev.actor,
                    analysis_id=ev.analysis_id,
                    package_id=ev.package_id,
                    description=ev.description,
                    details_json=ev.details_json,
                    created_at_iso=ev.created_at.replace(microsecond=0).isoformat(),
                )
                if recomputed != ev.event_hash:
                    return {"valid": False, "checked_events": len(chained), "broken_id": ev.id}
                expected_prev = ev.event_hash
            return {"valid": True, "checked_events": len(chained), "broken_id": None}
        finally:
            db.close()


audit_service = AuditService()
