from datetime import datetime, timezone
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session
from app.models import Task, TelemetrySample
from app.schemas import (
    TaskCreate,
    TaskPriority,
    TaskStatus,
    TaskUpdate,
    TelemetryCreate,
    TelemetrySummary,
    is_valid_transition,
)


class InvalidTaskTransitionError(Exception):
    def __init__(self, current: TaskStatus, target: TaskStatus):
        super().__init__(f"Invalid task status transition: {current.value} -> {target.value}")
        self.current = current
        self.target = target


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_telemetry_sample(db: Session, payload: TelemetryCreate) -> TelemetrySample:
    ts = _ensure_utc(payload.timestamp) or datetime.now(timezone.utc)
    sample = TelemetrySample(
        source_id=payload.source_id,
        metric_name=payload.metric_name,
        value=payload.value,
        unit=payload.unit,
        timestamp=ts,
        tags=payload.tags,
    )
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


def list_telemetry_samples(
    db: Session,
    source_id: str | None = None,
    metric_name: str | None = None,
    from_ts: datetime | None = None,
    to_ts: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[TelemetrySample]:
    stmt = select(TelemetrySample)
    if source_id is not None:
        stmt = stmt.where(TelemetrySample.source_id == source_id)
    if metric_name is not None:
        stmt = stmt.where(TelemetrySample.metric_name == metric_name)
    from_utc = _ensure_utc(from_ts)
    to_utc = _ensure_utc(to_ts)
    if from_utc is not None:
        stmt = stmt.where(TelemetrySample.timestamp >= from_utc)
    if to_utc is not None:
        stmt = stmt.where(TelemetrySample.timestamp <= to_utc)

    stmt = stmt.order_by(desc(TelemetrySample.timestamp), desc(TelemetrySample.id)).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def get_telemetry_summary(
    db: Session,
    source_id: str | None = None,
    metric_name: str | None = None,
    from_ts: datetime | None = None,
    to_ts: datetime | None = None,
) -> TelemetrySummary:
    filters = []
    if source_id is not None:
        filters.append(TelemetrySample.source_id == source_id)
    if metric_name is not None:
        filters.append(TelemetrySample.metric_name == metric_name)
    from_utc = _ensure_utc(from_ts)
    to_utc = _ensure_utc(to_ts)
    if from_utc is not None:
        filters.append(TelemetrySample.timestamp >= from_utc)
    if to_utc is not None:
        filters.append(TelemetrySample.timestamp <= to_utc)

    agg_stmt = select(
        func.count(TelemetrySample.id),
        func.min(TelemetrySample.value),
        func.max(TelemetrySample.value),
        func.avg(TelemetrySample.value),
    ).where(*filters)

    count_val, min_val, max_val, avg_val = db.execute(agg_stmt).one()

    latest_stmt = (
        select(TelemetrySample)
        .where(*filters)
        .order_by(desc(TelemetrySample.timestamp), desc(TelemetrySample.id))
        .limit(1)
    )
    latest_sample = db.scalars(latest_stmt).first()

    return TelemetrySummary(
        source_id=source_id,
        metric_name=metric_name,
        count=int(count_val or 0),
        min_value=float(min_val) if min_val is not None else None,
        max_value=float(max_val) if max_val is not None else None,
        avg_value=float(avg_val) if avg_val is not None else None,
        latest_value=float(latest_sample.value) if latest_sample is not None else None,
        latest_timestamp=latest_sample.timestamp if latest_sample is not None else None,
    )


def create_task(db: Session, payload: TaskCreate) -> Task:
    now = datetime.now(timezone.utc)
    task = Task(
        title=payload.title,
        description=payload.description,
        priority=payload.priority.value,
        status=TaskStatus.pending.value,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_tasks(
    db: Session,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Task]:
    stmt = select(Task)
    if status is not None:
        stmt = stmt.where(Task.status == status.value)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority.value)
    stmt = stmt.order_by(asc(Task.id)).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def get_task(db: Session, task_id: int) -> Task | None:
    return db.get(Task, task_id)


def update_task(db: Session, task: Task, payload: TaskUpdate) -> Task:
    current_status = TaskStatus(task.status)
    if payload.status is not None and not is_valid_transition(current_status, payload.status):
        raise InvalidTaskTransitionError(current_status, payload.status)

    if payload.title is not None:
        task.title = payload.title
    if payload.description is not None:
        task.description = payload.description
    if payload.priority is not None:
        task.priority = payload.priority.value
    if payload.status is not None:
        task.status = payload.status.value

    task.updated_at = datetime.now(timezone.utc)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, task: Task) -> None:
    db.delete(task)
    db.commit()