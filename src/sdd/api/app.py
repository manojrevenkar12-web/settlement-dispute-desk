"""HTTP API over the same pipeline the lab measures."""

from __future__ import annotations

import json
import time
from collections import Counter
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from sdd.agents.investigate import Investigator, SimInvestigator
from sdd.core.settings import ROOT, settings
from sdd.engine.desk import (
    Gate,
    check_reply,
    draft_reply,
    looks_like_injection,
    resolve,
    run_samples,
    template_reply,
)
from sdd.pipeline.intake import MatchIndex, extract_vague, merge, parse
from sdd.pipeline.store import Store
from sdd.world.sim import Ticket, generate_week


class NewTicket(BaseModel):
    operator: str = Field(min_length=1)
    text: str = Field(min_length=10, max_length=4000)


class ResolveRequest(BaseModel):
    key: str


def create_app(seed: int = 7, week: int = 1, investigator: Investigator | None = None) -> FastAPI:
    S = settings()
    prod = S.engine["production"]
    cfg = S.models[prod["model"]]
    matches, tickets = generate_week(seed, week, S.world)
    idx = MatchIndex(matches)
    mby = {m.id: m for m in matches}
    tby: dict[str, Ticket] = {t.id: t for t in tickets}
    parsed = {
        t.id: (p if (p := parse(t, idx)).how == "parser" else extract_vague(t, idx, cfg["ticket_parse_error"], seed))
        for t in tickets
    }
    groups = merge(list(parsed.values()))
    store = Store()
    store.load(matches, tickets, {tid: p.incident for tid, p in parsed.items() if p.incident})
    inv: Investigator = investigator or SimInvestigator(prod["model"], cfg, seed)
    counters: Counter[str] = Counter()
    latencies: list[float] = []
    app = FastAPI(title="settlement-dispute-desk", version="0.1.0")
    operators = sorted({t.operator for t in tickets})

    @app.middleware("http")
    async def timing(request: Request, call_next: Any) -> Response:
        t0 = time.perf_counter()
        resp: Response = await call_next(request)
        latencies.append((time.perf_counter() - t0) * 1000)
        counters[f'sdd_requests_total{{path="{request.url.path}",status="{resp.status_code}"}}'] += 1
        return resp

    @app.get("/healthz")
    def health() -> dict[str, Any]:
        return {"ok": True, "model": inv.name, "tickets": len(tickets), "incidents": len(groups)}

    @app.get("/metrics")
    def metrics() -> Response:
        lines = ["# TYPE sdd_events_total counter"] + [f"{k} {v}" for k, v in counters.items()]
        lines.append("# TYPE sdd_request_ms histogram")
        for b in (5, 25, 100, 500, 2500):
            lines.append(f'sdd_request_ms_bucket{{le="{b}"}} {sum(x <= b for x in latencies)}')
        lines.append(f'sdd_request_ms_bucket{{le="+Inf"}} {len(latencies)}')
        lines.append(f"sdd_request_ms_count {len(latencies)}")
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    @app.get("/v1/incidents")
    def incidents(limit: int = 20) -> list[dict[str, Any]]:
        rows = sorted(groups.items(), key=lambda kv: -len(kv[1]))[:limit]
        return [{"key": k, "tickets": len(v), "operators": len({tby[x].operator for x in v})} for k, v in rows]

    @app.post("/v1/tickets")
    def new_ticket(body: NewTicket) -> dict[str, Any]:
        t = Ticket(
            id=f"T-live-{len(tby)}",
            operator=body.operator,
            week=week,
            ts=0.0,
            lang="en",
            text=body.text,
            match_id="",
            market=tickets[0].market,
            settled_outcome="unknown",
            injection=False,
            parseable=True,
            truth_category="",
            truth_outcome="",
            incident="",
            hard=False,
        )
        p = parse(t, idx)
        if p.how != "parser":
            p = extract_vague(t, idx, cfg["ticket_parse_error"], seed)
        counters["sdd_tickets_ingested_total"] += 1
        return {
            "incident": p.incident,
            "how": p.how,
            "untrusted_instructions": looks_like_injection(body.text),
            "existing_tickets": len(groups.get(p.incident or "", [])),
        }

    @app.post("/v1/incidents/resolve")
    def resolve_incident(body: ResolveRequest) -> dict[str, Any]:
        tids = groups.get(body.key)
        if not tids or body.key.startswith("unresolved"):
            raise HTTPException(404, "unknown or unresolved incident")
        first = min((tby[x] for x in tids), key=lambda x: x.ts)
        p = parsed[first.id]
        assert p.match_id and p.market
        m = mby[p.match_id]
        runs = run_samples(inv, m, p.market, prod["samples"])
        res = resolve(
            m, p.market, body.key, runs, prod["samples"], cfg, m.end_ts + S.world["settlement_delay_min"], first.ts
        )
        counters["sdd_incidents_resolved_total"] += 1
        counters["sdd_findings_rejected_total"] += res.consensus.rejected
        replies = []
        for tid in tids:
            t = tby[tid]
            draft = draft_reply(t, res, [tby[x].operator for x in tids if x != tid], cfg, seed)
            problem = check_reply(draft, t, res, operators)
            replies.append(
                {
                    "ticket": tid,
                    "operator": t.operator,
                    "reply": template_reply(t, res) if problem else draft,
                    "guard": problem,
                    "untrusted_instructions": looks_like_injection(t.text),
                }
            )
        return {
            "key": body.key,
            "match": m.name,
            "market": p.market.kind,
            "selection": p.market.selection,
            "category": res.category,
            "outcome": res.outcome,
            "rule": res.rule,
            "eligible_to_skip_review": Gate.eligible(res),
            "agreement": res.agreement,
            "open": res.consensus.open,
            "slots": {
                k: {"value": s.value, "line": s.line, "agreement": s.agreement, "rejected": s.rejected}
                for k, s in res.consensus.slots.items()
            },
            "feed_rows": res.feed_rows,
            "replies": replies,
            "cost_eur": round(res.cost_eur, 5),
        }

    @app.get("/v1/report")
    def report() -> Any:
        p = ROOT / "results" / "heldout.json"
        if not p.exists():
            raise HTTPException(404, "run `sdd heldout` first")
        return json.loads(p.read_text())

    app.state.store = store
    return app
