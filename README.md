REST API built with FastAPI, Pydantic v2, SQLAlchemy 2.0, and SQLite for ingesting and querying telemetry metrics and managing workflow tasks with validated status transitions.

## Endpoints
- `GET /health` — Health check
- `POST /telemetry` — Ingest a telemetry sample (`201 Created`)
- `GET /telemetry` — Filter samples by `source_id`, `metric_name`, `from_ts`, `to_ts`, `limit`, and `offset`
- `GET /telemetry/summary` — Compute `count`, `min_value`, `max_value`, `avg_value`, and latest sample stats
- `POST /tasks` — Create a task (`201 Created`, initial status `pending`)
- `GET /tasks` — List/filter tasks by `status` and `priority`
- `GET /tasks/{task_id}` — Get a task by ID (`404` if missing)
- `PATCH /tasks/{task_id}` — Update task fields and enforce status transitions (`409` on invalid transition)
- `DELETE /tasks/{task_id}` — Delete a task (`204 No Content`)