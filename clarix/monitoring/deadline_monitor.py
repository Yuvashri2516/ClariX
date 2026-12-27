"""Periodic deadline monitoring module using APScheduler for ClariX."""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import math
import threading
from typing import Any
import uuid

from apscheduler.schedulers import SchedulerAlreadyRunningError, SchedulerNotRunningError
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import AuditLog, Commitment, Conversation, utc_now
from clarix.monitoring.commitment_tracker import (
    CommitmentTrackerError,
    DEFAULT_OVERDUE_STATUSES,
    get_overdue_commitments,
)

logger = logging.getLogger(__name__)

ALERT_ACTION: str = "overdue_deadline_alert"
ALERT_TYPE: str = "overdue_deadline"
DEFAULT_MONITOR_ID: str = "deadline_monitor"
DEFAULT_INTERVAL_SECONDS: float = 60.0


class DeadlineMonitorError(Exception):
    """Base exception for deadline monitoring operations."""


@dataclass(frozen=True, slots=True)
class OverdueAlert:
    """Immutable payload describing a newly detected overdue commitment alert."""

    commitment_id: int
    conversation_id: int
    company_id: int
    status: str
    priority: str
    owner: str | None
    due_at: datetime
    detected_at: datetime
    correlation_id: str
    audit_log_id: int


def _validate_positive_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is strictly positive (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer, got {value!r}.")


def _validate_interval(interval_seconds: float | int) -> float:
    """Validate monitoring interval is a finite positive number."""
    if isinstance(interval_seconds, bool) or not isinstance(
        interval_seconds, (int, float)
    ):
        raise ValueError(
            f"interval_seconds must be a positive number, got {interval_seconds!r}."
        )
    interval = float(interval_seconds)
    if not math.isfinite(interval) or interval <= 0.0:
        raise ValueError(
            f"interval_seconds must be finite and > 0, got {interval_seconds!r}."
        )
    return interval


def _require_aware_utc(dt: datetime, field_name: str) -> datetime:
    """Validate that a datetime is timezone-aware and convert it to UTC."""
    if not isinstance(dt, datetime):
        raise ValueError(f"{field_name} must be a datetime object, got {dt!r}.")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(
            f"{field_name} must be timezone-aware (UTC recommended), got naive {dt!r}."
        )
    return dt.astimezone(timezone.utc)


def _normalize_utc_readback(dt: datetime) -> datetime:
    """Normalize SQLite naive UTC readback to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_PENDING_ALERTS_KEY: str = "_clarix_pending_overdue_alerts"
_ALERT_HOOKS_REGISTERED_KEY: str = "_clarix_overdue_alert_hooks_registered"


def _alert_exists(session: Session, commitment_id: int) -> bool:
    """Return True if an automated overdue alert already exists for commitment_id."""
    stmt = (
        select(AuditLog.id)
        .where(
            AuditLog.entity_type == "commitment",
            AuditLog.entity_id == commitment_id,
            AuditLog.action == ALERT_ACTION,
            AuditLog.actor_type == "automation",
        )
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none() is not None


def _dispatch_pending_alerts(session: Session) -> None:
    """Fire queued (callback, alert) pairs only after the outer transaction commits."""
    if session.in_nested_transaction():
        # A nested SAVEPOINT released; wait until the outer transaction commits.
        return
    pending: list[tuple[Callable[[OverdueAlert], None], OverdueAlert]] | None = (
        session.info.pop(_PENDING_ALERTS_KEY, None)
    )
    if not pending:
        return
    for callback, alert in pending:
        _safe_invoke_callback(callback, [alert])


def _discard_pending_alerts(session: Session) -> None:
    """Drop queued alerts when the outer transaction rolls back."""
    if session.in_nested_transaction():
        # A nested SAVEPOINT rolled back; keep alerts queued for the outer tx.
        return
    session.info.pop(_PENDING_ALERTS_KEY, None)


def _queue_alerts_after_commit(
    session: Session,
    callback: Callable[[OverdueAlert], None] | None,
    alerts: list[OverdueAlert],
) -> None:
    """Defer alert_callback execution until the caller's transaction commits."""
    if callback is None or not alerts:
        return
    if not session.info.get(_ALERT_HOOKS_REGISTERED_KEY):
        event.listen(session, "after_commit", _dispatch_pending_alerts)
        event.listen(session, "after_rollback", _discard_pending_alerts)
        session.info[_ALERT_HOOKS_REGISTERED_KEY] = True
    pending = session.info.setdefault(_PENDING_ALERTS_KEY, [])
    pending.extend((callback, alert) for alert in alerts)


def _existing_alerted_commitment_ids(
    session: Session,
    commitment_ids: Collection[int],
) -> set[int]:
    """Return commitment IDs that already have a persisted overdue alert."""
    if not commitment_ids:
        return set()
    stmt = (
        select(AuditLog.entity_id)
        .where(
            AuditLog.entity_type == "commitment",
            AuditLog.entity_id.in_(commitment_ids),
            AuditLog.action == ALERT_ACTION,
            AuditLog.actor_type == "automation",
        )
        .distinct()
    )
    return set(session.execute(stmt).scalars().all())


def _safe_invoke_callback(
    callback: Callable[[OverdueAlert], None] | None,
    alerts: list[OverdueAlert],
) -> None:
    """Invoke alert_callback for each alert without propagating handler crashes."""
    if callback is None:
        return
    for alert in alerts:
        try:
            callback(alert)
        except Exception:  # noqa: BLE001
            logger.exception(
                "Alert callback failed for commitment_id=%s", alert.commitment_id
            )


def check_overdue_deadlines(
    session: Session,
    *,
    as_of: datetime | None = None,
    company_id: int | None = None,
    statuses: Collection[str] | None = None,
    alert_callback: Callable[[OverdueAlert], None] | None = None,
    monitor_id: str = DEFAULT_MONITOR_ID,
    correlation_id: str | None = None,
) -> list[OverdueAlert]:
    """Scan for overdue commitments and record deduplicated alerts in ``audit_logs``.

    Does **not** modify any commitment's status (never marks commitments as
    fulfilled or breached). Flushes inside per-commitment SAVEPOINTs and leaves
    ``session.commit()`` to the caller.

    Duplicate alerts are prevented both by a fast-path check and durably at the
    database level via the partial unique index
    ``ux_audit_commitment_overdue_alert``. Concurrent uniqueness conflicts are
    absorbed per commitment without aborting other alerts in the same scan.

    When ``alert_callback`` is provided, invocation is deferred via session
    ``after_commit`` / ``after_rollback`` hooks so it runs **only** after the
    caller's outer transaction commits successfully.

    Raises:
        ValueError: If ``as_of`` is naive, ``company_id`` invalid, or ``statuses`` invalid.
        DeadlineMonitorError: If commitment lookup or alert persistence fails.
    """
    cutoff = utc_now() if as_of is None else _require_aware_utc(as_of, "as_of")
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")
    if not isinstance(monitor_id, str) or not monitor_id.strip():
        raise ValueError("monitor_id must be a non-empty string.")
    if len(monitor_id) > 120:
        raise ValueError("monitor_id must be at most 120 characters.")

    run_correlation_id = correlation_id or f"deadline-check-{uuid.uuid4().hex[:12]}"
    if len(run_correlation_id) > 100:
        raise ValueError("correlation_id must be at most 100 characters.")

    target_statuses = DEFAULT_OVERDUE_STATUSES if statuses is None else statuses

    try:
        overdue: list[Commitment] = get_overdue_commitments(
            session,
            as_of=cutoff,
            company_id=company_id,
            statuses=target_statuses,
        )
    except CommitmentTrackerError as exc:
        raise DeadlineMonitorError(
            f"Failed to query overdue commitments: {exc}"
        ) from exc

    if not overdue:
        return []

    try:
        already_alerted = _existing_alerted_commitment_ids(
            session, [c.id for c in overdue]
        )
        new_overdue = [c for c in overdue if c.id not in already_alerted]
        if not new_overdue:
            return []

        conv_ids = {c.conversation_id for c in new_overdue}
        conv_company_map = dict(
            session.execute(
                select(Conversation.id, Conversation.company_id).where(
                    Conversation.id.in_(conv_ids)
                )
            ).all()
        )

        alerts: list[OverdueAlert] = []
        for commitment in new_overdue:
            if commitment.due_at is None:
                continue
            due_utc = _normalize_utc_readback(commitment.due_at)
            resolved_company_id = conv_company_map[commitment.conversation_id]
            state_payload: dict[str, Any] = {
                "alert_type": ALERT_TYPE,
                "company_id": resolved_company_id,
                "conversation_id": commitment.conversation_id,
                "status": commitment.status,
                "priority": commitment.priority,
                "owner": commitment.owner,
                "due_at": due_utc.isoformat().replace("+00:00", "Z"),
                "detected_at": cutoff.isoformat().replace("+00:00", "Z"),
            }
            audit_entry = AuditLog(
                entity_type="commitment",
                entity_id=commitment.id,
                action=ALERT_ACTION,
                actor_type="automation",
                actor_id=monitor_id,
                correlation_id=run_correlation_id,
                previous_state_json=None,
                new_state_json=state_payload,
                reason=(
                    f"Commitment overdue past deadline "
                    f"{state_payload['due_at']} (checked at {state_payload['detected_at']})."
                ),
            )
            try:
                with session.begin_nested():
                    session.add(audit_entry)
                    session.flush()
            except IntegrityError as exc:
                # Another concurrent scan committed an alert for this commitment.
                if _alert_exists(session, commitment.id):
                    continue
                raise DeadlineMonitorError(
                    f"Integrity error recording overdue alert for commitment "
                    f"id={commitment.id}: {exc}"
                ) from exc

            alerts.append(
                OverdueAlert(
                    commitment_id=commitment.id,
                    conversation_id=commitment.conversation_id,
                    company_id=resolved_company_id,
                    status=commitment.status,
                    priority=commitment.priority,
                    owner=commitment.owner,
                    due_at=due_utc,
                    detected_at=cutoff,
                    correlation_id=run_correlation_id,
                    audit_log_id=audit_entry.id,
                )
            )
    except DeadlineMonitorError:
        raise
    except SQLAlchemyError as exc:
        raise DeadlineMonitorError(
            f"Database error while recording overdue alerts: {exc}"
        ) from exc

    _queue_alerts_after_commit(session, alert_callback, alerts)
    return alerts


class DeadlineMonitor:
    """APScheduler-backed periodic monitor for overdue ClariX commitments."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        *,
        interval_seconds: float | int = DEFAULT_INTERVAL_SECONDS,
        company_id: int | None = None,
        statuses: Collection[str] | None = None,
        alert_callback: Callable[[OverdueAlert], None] | None = None,
        monitor_id: str = DEFAULT_MONITOR_ID,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        if not callable(session_factory):
            raise ValueError("session_factory must be callable.")
        if not callable(clock):
            raise ValueError("clock must be callable.")
        self._interval_seconds = _validate_interval(interval_seconds)
        if company_id is not None:
            _validate_positive_int(company_id, "company_id")
        if not isinstance(monitor_id, str) or not monitor_id.strip():
            raise ValueError("monitor_id must be a non-empty string.")

        self._session_factory = session_factory
        self._company_id = company_id
        self._statuses = None if statuses is None else frozenset(statuses)
        self._alert_callback = alert_callback
        self._monitor_id = monitor_id
        self._clock = clock

        self._lock = threading.Lock()
        self._scheduler: BackgroundScheduler | None = None
        self._job_id = f"deadline-monitor-{monitor_id}-{uuid.uuid4().hex[:8]}"
        self.last_error: Exception | None = None

    @property
    def interval_seconds(self) -> float:
        """Configured monitoring interval in seconds."""
        return self._interval_seconds

    @property
    def company_id(self) -> int | None:
        """Optional company ID filter (``None`` monitors all companies)."""
        return self._company_id

    @property
    def is_running(self) -> bool:
        """Return ``True`` if the underlying APScheduler instance is running."""
        with self._lock:
            return self._scheduler is not None and bool(self._scheduler.running)

    def check_once(self, *, as_of: datetime | None = None) -> list[OverdueAlert]:
        """Run one deadline check inside a fresh session, committing alerts safely."""
        session: Session | None = None
        alerts: list[OverdueAlert] = []
        try:
            cutoff = self._clock() if as_of is None else as_of
            cutoff_utc = _require_aware_utc(cutoff, "as_of")
            session = self._session_factory()
            alerts = check_overdue_deadlines(
                session,
                as_of=cutoff_utc,
                company_id=self._company_id,
                statuses=self._statuses,
                alert_callback=self._alert_callback,
                monitor_id=self._monitor_id,
            )
            session.commit()
            self.last_error = None
        except Exception as exc:
            self.last_error = exc
            if session is not None:
                try:
                    session.rollback()
                except SQLAlchemyError:
                    logger.exception("Rollback failed during deadline check.")
            if isinstance(exc, (DeadlineMonitorError, ValueError)):
                raise
            raise DeadlineMonitorError(f"Deadline check failed: {exc}") from exc
        finally:
            if session is not None:
                try:
                    session.close()
                except SQLAlchemyError:
                    logger.exception("Closing session failed during deadline check.")

        return alerts

    def _run_scheduled_check(self) -> None:
        """APScheduler job entrypoint that swallows and logs runtime failures."""
        try:
            self.check_once()
        except Exception:  # noqa: BLE001
            logger.exception(
                "Scheduled deadline check failed for monitor_id=%s", self._monitor_id
            )

    def start(self, *, run_immediately: bool = False) -> None:
        """Start periodic deadline monitoring safely (idempotent if already running)."""
        with self._lock:
            if self._scheduler is not None and self._scheduler.running:
                return
            scheduler = BackgroundScheduler(timezone=timezone.utc)
            trigger = IntervalTrigger(
                seconds=self._interval_seconds, timezone=timezone.utc
            )
            next_run_time = utc_now() if run_immediately else None
            kwargs: dict[str, Any] = {
                "trigger": trigger,
                "id": self._job_id,
                "name": f"ClariX deadline monitor ({self._monitor_id})",
                "replace_existing": True,
                "max_instances": 1,
                "coalesce": True,
            }
            if run_immediately:
                kwargs["next_run_time"] = next_run_time
            try:
                scheduler.add_job(self._run_scheduled_check, **kwargs)
                scheduler.start()
            except SchedulerAlreadyRunningError:
                return
            except Exception as exc:
                if scheduler.running:
                    try:
                        scheduler.shutdown(wait=False)
                    except Exception:  # noqa: BLE001
                        pass
                raise DeadlineMonitorError(
                    f"Failed to start deadline monitor scheduler: {exc}"
                ) from exc
            self._scheduler = scheduler

    def stop(self, *, wait: bool = True) -> None:
        """Stop the scheduler safely (idempotent if not running)."""
        with self._lock:
            scheduler = self._scheduler
            self._scheduler = None
        if scheduler is None:
            return
        try:
            if scheduler.running:
                scheduler.shutdown(wait=wait)
        except SchedulerNotRunningError:
            return
        except Exception as exc:
            raise DeadlineMonitorError(
                f"Failed to stop deadline monitor scheduler: {exc}"
            ) from exc


def start_monitoring(
    session_factory: Callable[[], Session],
    *,
    interval_seconds: float | int = DEFAULT_INTERVAL_SECONDS,
    company_id: int | None = None,
    statuses: Collection[str] | None = None,
    alert_callback: Callable[[OverdueAlert], None] | None = None,
    monitor_id: str = DEFAULT_MONITOR_ID,
    clock: Callable[[], datetime] = utc_now,
    run_immediately: bool = False,
) -> DeadlineMonitor:
    """Create and start a ``DeadlineMonitor`` scheduler instance."""
    monitor = DeadlineMonitor(
        session_factory,
        interval_seconds=interval_seconds,
        company_id=company_id,
        statuses=statuses,
        alert_callback=alert_callback,
        monitor_id=monitor_id,
        clock=clock,
    )
    monitor.start(run_immediately=run_immediately)
    return monitor


def stop_monitoring(monitor: DeadlineMonitor, *, wait: bool = True) -> None:
    """Stop a running ``DeadlineMonitor`` safely."""
    monitor.stop(wait=wait)


__all__ = [
    "ALERT_ACTION",
    "ALERT_TYPE",
    "DEFAULT_MONITOR_ID",
    "DEFAULT_INTERVAL_SECONDS",
    "DeadlineMonitorError",
    "OverdueAlert",
    "check_overdue_deadlines",
    "DeadlineMonitor",
    "start_monitoring",
    "stop_monitoring",
]
