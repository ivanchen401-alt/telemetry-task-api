from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from app.db import Base, engine, get_db
from app.repository import (
    InvalidTaskTransitionError,
    create_task,
    create_telemetry_sample,
    delete_task,
    get_task,
    get_telemetry_summary,
    list_tasks,
    list_telemetry_samples,
    update_task,
)
from app.schemas import (
    TaskCreate,
    TaskPriority,
    TaskRead,
    TaskStatus,
    TaskUpdate,
    TelemetryCreate,
    TelemetryRead,
    TelemetrySummary,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Telemetry & Task Management REST API",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/telemetry", response_model=TelemetryRead, status_code=status.HTTP_201_CREATED)
def ingest_telemetry(payload: TelemetryCreate, db: Session = Depends(get_db)) -> TelemetryRead:
    sample = create_telemetry_sample(db, payload)
    return TelemetryRead.model_validate(sample)


@app.get("/telemetry", response_model=list[TelemetryRead])
def query_telemetry(
    source_id: str | None = None,
    metric_name: str | None = None,
    from_ts: datetime | None = None,
    to_ts: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[TelemetryRead]:
    rows = list_telemetry_samples(
        db=db,
        source_id=source_id,
        metric_name=metric_name,
        from_ts=from_ts,
        to_ts=to_ts,
        limit=limit,
        offset=offset,
    )
    return [TelemetryRead.model_validate(r) for r in rows]


@app.get("/telemetry/summary", response_model=TelemetrySummary)
def summarize_telemetry(
    source_id: str | None = None,
    metric_name: str | None = None,
    from_ts: datetime | None = None,
    to_ts: datetime | None = None,
    db: Session = Depends(get_db),
) -> TelemetrySummary:
    return get_telemetry_summary(
        db=db,
        source_id=source_id,
        metric_name=metric_name,
        from_ts=from_ts,
        to_ts=to_ts,
    )


@app.post("/tasks", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task_endpoint(payload: TaskCreate, db: Session = Depends(get_db)) -> TaskRead:
    task = create_task(db, payload)
    return TaskRead.model_validate(task)


@app.get("/tasks", response_model=list[TaskRead])
def list_tasks_endpoint(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[TaskRead]:
    tasks = list_tasks(
        db=db,
        status=status_filter,
        priority=priority,
        limit=limit,
        offset=offset,
    )
    return [TaskRead.model_validate(t) for t in tasks]


@app.get("/tasks/{task_id}", response_model=TaskRead)
def get_task_endpoint(task_id: int, db: Session = Depends(get_db)) -> TaskRead:
    task = get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskRead.model_validate(task)


@app.patch("/tasks/{task_id}", response_model=TaskRead)
def update_task_endpoint(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)) -> TaskRead:
    task = get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    try:
        updated = update_task(db, task, payload)
    except InvalidTaskTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return TaskRead.model_validate(updated)


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_endpoint(task_id: int, db: Session = Depends(get_db)) -> Response:
    task = get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    delete_task(db, task)
    return Response(status_code=status.HTTP_204_NO_CONTENT)