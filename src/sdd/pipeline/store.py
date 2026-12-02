"""
The data layer: feed rows, official report lines and tickets in DuckDB. Agents' tools
query it; the weekly export writes Parquet for the warehouse.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from sdd.world.sim import Match, Ticket


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = duckdb.connect(path)
        self.db.execute(
            "create table if not exists feed(match_id varchar, stat varchar, ts double, value varchar, row_id varchar)"
        )
        self.db.execute("create table if not exists report(match_id varchar, line_no integer, text varchar)")
        self.db.execute(
            "create table if not exists tickets(id varchar, operator varchar, week integer, ts double, "
            "lang varchar, text varchar, incident varchar)"
        )

    def load(self, matches: list[Match], tickets: list[Ticket], incident_of: dict[str, str] | None = None) -> None:
        feed = [(m.id, k, ts, repr(v), row) for m in matches for k, rows in m.feed.items() for ts, v, row in rows]
        rep = [(m.id, i, line) for m in matches for i, line in enumerate(m.report)]
        tk = [(t.id, t.operator, t.week, t.ts, t.lang, t.text, (incident_of or {}).get(t.id)) for t in tickets]
        if feed:
            self.db.executemany("insert into feed values (?, ?, ?, ?, ?)", feed)
        if rep:
            self.db.executemany("insert into report values (?, ?, ?)", rep)
        if tk:
            self.db.executemany("insert into tickets values (?, ?, ?, ?, ?, ?, ?)", tk)

    def feed_history(self, match_id: str, stat: str, until: float) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "select ts, value, row_id from feed where match_id = ? and stat = ? and ts <= ? order by ts",
            [match_id, stat, until],
        ).fetchall()
        return [{"ts": r[0], "value": r[1], "row": r[2]} for r in rows]

    def report_lines(self, match_id: str) -> list[str]:
        return [
            r[0]
            for r in self.db.execute(
                "select text from report where match_id = ? order by line_no", [match_id]
            ).fetchall()
        ]

    def incident_sizes(self) -> list[tuple[str, int, int]]:
        """Tickets and distinct operators per incident, largest first."""
        return self.db.execute(
            "select incident, count(*) as tickets, count(distinct operator) as operators from tickets "
            "where incident is not null group by incident order by tickets desc"
        ).fetchall()

    def export(self, out_dir: Path) -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for table in ("feed", "report", "tickets"):
            p = out_dir / f"{table}.parquet"
            self.db.execute(f"copy {table} to '{p}' (format parquet)")
            paths.append(p)
        return paths
