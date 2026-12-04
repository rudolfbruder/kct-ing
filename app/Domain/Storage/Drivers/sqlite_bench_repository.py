"""Bench tables for the SQLite driver. Lists and nested data are JSON text.

    bench_cases        one row per case (the desired verdict and reason)
    bench_case_steps   the case's test steps with their desired result, reason and evidence
    bench_runs         one row per run: status, figures, and as JSON the copy of the case it
                       ran against, the prompts, the RunResult and the RunScore
    bench_run_parts    each evidence part sent to the AI and what it answered
    bench_run_steps    the result of each step (flat, for SQL)
    bench_citations    every citation with its check (flat, for SQL)

The flat tables repeat what is in bench_runs.result, so reports can be plain SQL:

    SELECT case_reference, step_ref, quote FROM bench_citations WHERE "check" = 'not_found';
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import List, Optional

from app.Domain.Bench.Data.run_result import RunResult, RunScore
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import Run, RunMetadata, RunPart
from app.Domain.Storage.Exceptions import RecordNotFoundError

SCHEMA = """
CREATE TABLE IF NOT EXISTS bench_cases (
    id               TEXT PRIMARY KEY,
    reference        TEXT NOT NULL UNIQUE,
    title            TEXT NOT NULL,
    control          TEXT NOT NULL,
    desired_verdict  TEXT CHECK (desired_verdict IN ('effective', 'not_effective')),
    desired_reason   TEXT NOT NULL,
    archived         INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bench_case_steps (
    case_id           TEXT NOT NULL REFERENCES bench_cases (id),
    position          INTEGER NOT NULL,
    ref               TEXT NOT NULL,
    description       TEXT NOT NULL,
    desired_result    TEXT NOT NULL CHECK (desired_result IN ('pass', 'fail')),
    desired_reason    TEXT NOT NULL,
    desired_evidence  TEXT NOT NULL,
    PRIMARY KEY (case_id, ref)
);

CREATE TABLE IF NOT EXISTS bench_runs (
    id                TEXT PRIMARY KEY,
    case_id           TEXT NOT NULL,
    case_reference    TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('queued', 'running', 'completed', 'failed')),
    label             TEXT NOT NULL,
    provider          TEXT NOT NULL,
    model             TEXT NOT NULL,
    prompt_hash       TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    finished_at       TEXT,
    parts_total       INTEGER NOT NULL DEFAULT 0,
    parts_done        INTEGER NOT NULL DEFAULT 0,
    parts_failed      INTEGER NOT NULL DEFAULT 0,
    verdict           TEXT,
    needs_review      INTEGER,
    verdict_match     INTEGER,
    steps_matched     INTEGER,
    steps_total       INTEGER,
    input_tokens      INTEGER NOT NULL DEFAULT 0,
    output_tokens     INTEGER NOT NULL DEFAULT 0,
    estimated_cost    REAL,
    duration_seconds  REAL,
    error             TEXT NOT NULL DEFAULT '',
    case_snapshot     TEXT NOT NULL,
    prompts           TEXT NOT NULL,
    result            TEXT,
    score             TEXT
);

CREATE TABLE IF NOT EXISTS bench_run_parts (
    run_id    TEXT NOT NULL REFERENCES bench_runs (id),
    position  INTEGER NOT NULL,
    file      TEXT NOT NULL,
    label     TEXT NOT NULL,
    status    TEXT NOT NULL,
    data      TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);

CREATE TABLE IF NOT EXISTS bench_run_steps (
    run_id          TEXT NOT NULL REFERENCES bench_runs (id),
    case_reference  TEXT NOT NULL,
    position        INTEGER NOT NULL,
    step_ref        TEXT NOT NULL,
    result          TEXT NOT NULL,
    reason          TEXT NOT NULL,
    desired_result  TEXT,
    "match"         INTEGER,
    PRIMARY KEY (run_id, step_ref)
);

CREATE TABLE IF NOT EXISTS bench_citations (
    run_id          TEXT NOT NULL REFERENCES bench_runs (id),
    case_reference  TEXT NOT NULL,
    step_ref        TEXT NOT NULL,
    citation_id     TEXT NOT NULL,
    file            TEXT NOT NULL,
    part            TEXT NOT NULL,
    page            INTEGER,
    location        TEXT NOT NULL,
    quote           TEXT NOT NULL,
    "check"         TEXT NOT NULL,
    found_page      INTEGER,
    note            TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS bench_runs_case_reference ON bench_runs (case_reference);
CREATE INDEX IF NOT EXISTS bench_citations_run_id ON bench_citations (run_id);
"""

RUN_COLUMNS = [f for f in RunMetadata.model_fields if f not in ("run_id",)]
BOOLEAN_COLUMNS = ("needs_review", "verdict_match")


class SqliteBenchRepository:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript(SCHEMA)

    # --- cases -----------------------------------------------------------------------

    def save_case(self, case: Case) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO bench_cases (id, reference, title, control, desired_verdict, desired_reason, archived, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET reference = excluded.reference, title = excluded.title, "
                "control = excluded.control, desired_verdict = excluded.desired_verdict, "
                "desired_reason = excluded.desired_reason, archived = excluded.archived, "
                "updated_at = excluded.updated_at",
                (case.id, case.reference, case.title, case.control, case.desired_verdict, case.desired_reason,
                 int(case.archived), case.created_at, case.updated_at),
            )
            con.execute("DELETE FROM bench_case_steps WHERE case_id = ?", (case.id,))
            con.executemany(
                "INSERT INTO bench_case_steps (case_id, position, ref, description, desired_result, desired_reason, "
                "desired_evidence) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(case.id, position, s.ref, s.description, s.desired_result, s.desired_reason,
                  json.dumps([e.model_dump() for e in s.desired_evidence], ensure_ascii=False))
                 for position, s in enumerate(case.steps, start=1)],
            )

    def find_case(self, reference: str) -> Case:
        with self._connect() as con:
            row = con.execute("SELECT * FROM bench_cases WHERE reference = ?", (reference,)).fetchone()
            if row is None:
                raise RecordNotFoundError(f"No bench case {reference}")
            return self._case(con, row)

    def cases(self, include_archived: bool = False) -> List[Case]:
        query = "SELECT * FROM bench_cases" + ("" if include_archived else " WHERE archived = 0")
        with self._connect() as con:
            return [self._case(con, row) for row in con.execute(query + " ORDER BY reference").fetchall()]

    @staticmethod
    def _case(con: sqlite3.Connection, row: sqlite3.Row) -> Case:
        steps = con.execute("SELECT * FROM bench_case_steps WHERE case_id = ? ORDER BY position",
                            (row["id"],)).fetchall()
        return Case(
            id=row["id"], reference=row["reference"], title=row["title"], control=row["control"],
            desired_verdict=row["desired_verdict"], desired_reason=row["desired_reason"],
            archived=bool(row["archived"]), created_at=row["created_at"], updated_at=row["updated_at"],
            steps=[dict(ref=s["ref"], description=s["description"], desired_result=s["desired_result"],
                        desired_reason=s["desired_reason"], desired_evidence=json.loads(s["desired_evidence"]))
                   for s in steps],
        )

    # --- runs ------------------------------------------------------------------------

    def create_run(self, run: Run) -> None:
        values = {k: _db(v) for k, v in run.metadata.model_dump(exclude={"run_id"}).items()}
        values.update(id=run.metadata.run_id, case_snapshot=run.case.model_dump_json(),
                      prompts=json.dumps(run.prompts, ensure_ascii=False))
        columns = ", ".join(values)
        with self._connect() as con:
            con.execute(f"INSERT INTO bench_runs ({columns}) VALUES ({', '.join('?' for _ in values)})",
                        list(values.values()))

    def update_run(self, run_id: str, **fields) -> None:
        unknown = set(fields) - set(RUN_COLUMNS)
        if unknown:
            raise ValueError(f"Unknown run fields: {sorted(unknown)}")
        if not fields:
            return
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self._connect() as con:
            changed = con.execute(f"UPDATE bench_runs SET {sets} WHERE id = ?",
                                  [_db(v) for v in fields.values()] + [run_id]).rowcount
        if not changed:
            raise RecordNotFoundError(f"No bench run {run_id}")

    def save_run_part(self, run_id: str, part: RunPart) -> None:
        with self._connect() as con:
            con.execute("INSERT INTO bench_run_parts (run_id, position, file, label, status, data) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (run_id, part.position, part.file, part.label, part.status, part.model_dump_json()))

    def finish_run(self, run_id: str, result: RunResult, score: Optional[RunScore], **fields) -> None:
        self.update_run(run_id, **fields)
        desired = {s.ref: s for s in score.steps} if score else {}
        with self._connect() as con:
            con.execute("UPDATE bench_runs SET result = ?, score = ? WHERE id = ?",
                        (result.model_dump_json(), score.model_dump_json() if score else None, run_id))
            con.execute("DELETE FROM bench_run_steps WHERE run_id = ?", (run_id,))
            con.execute("DELETE FROM bench_citations WHERE run_id = ?", (run_id,))
            con.executemany(
                'INSERT INTO bench_run_steps (run_id, case_reference, position, step_ref, result, reason, '
                'desired_result, "match") VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                [(run_id, result.case_reference, position, s.ref, s.result, s.reason,
                  desired[s.ref].desired_result if s.ref in desired else None,
                  int(desired[s.ref].match) if s.ref in desired else None)
                 for position, s in enumerate(result.steps, start=1)],
            )
            con.executemany(
                'INSERT INTO bench_citations (run_id, case_reference, step_ref, citation_id, file, part, page, '
                'location, quote, "check", found_page, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                [(run_id, result.case_reference, s.ref, c.id, c.file, c.part, c.page, c.location, c.quote,
                  c.check, c.found_page, c.note)
                 for s in result.steps for c in s.citations],
            )

    def find_run(self, run_id: str) -> Run:
        with self._connect() as con:
            row = con.execute("SELECT * FROM bench_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise RecordNotFoundError(f"No bench run {run_id}")
            parts = con.execute("SELECT data FROM bench_run_parts WHERE run_id = ? ORDER BY position",
                                (run_id,)).fetchall()
        return Run(
            metadata=_metadata(row),
            case=Case.model_validate_json(row["case_snapshot"]),
            prompts=json.loads(row["prompts"]),
            parts=[RunPart.model_validate_json(p["data"]) for p in parts],
            result=RunResult.model_validate_json(row["result"]) if row["result"] else None,
            score=RunScore.model_validate_json(row["score"]) if row["score"] else None,
        )

    def runs(self, case_reference: Optional[str] = None) -> List[RunMetadata]:
        query, params = "SELECT * FROM bench_runs", ()
        if case_reference is not None:
            query, params = query + " WHERE case_reference = ?", (case_reference,)
        with self._connect() as con:
            rows = con.execute(query + " ORDER BY created_at DESC, rowid DESC", params).fetchall()
        return [_metadata(r) for r in rows]

    def _connect(self) -> "_Connection":
        return _Connection(self.path)


class _Connection:
    """A fresh connection per operation; commits on success, rolls back on error."""

    def __init__(self, path: Path) -> None:
        self.con = sqlite3.connect(path, timeout=30)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")

    def __enter__(self) -> sqlite3.Connection:
        return self.con.__enter__()

    def __exit__(self, *exc) -> None:
        with closing(self.con):
            self.con.__exit__(*exc)


def _db(value):
    return int(value) if isinstance(value, bool) else value


def _metadata(row: sqlite3.Row) -> RunMetadata:
    values = {k: row[k] for k in RUN_COLUMNS}
    for column in BOOLEAN_COLUMNS:
        if values[column] is not None:
            values[column] = bool(values[column])
    return RunMetadata(run_id=row["id"], **values)
