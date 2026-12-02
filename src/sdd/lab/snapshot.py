"""Dashboard data: the held-out results plus a few incident case files rebuilt with their evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sdd.agents.investigate import SimInvestigator
from sdd.core.settings import settings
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
from sdd.rules.settlement import keys_for
from sdd.world.sim import generate_week


def case_files(seed: int, week: int, limit: int = 6) -> list[dict[str, Any]]:
    S = settings()
    prod = S.engine["production"]
    cfg = S.models[prod["model"]]
    matches, tickets = generate_week(seed, week, S.world)
    idx = MatchIndex(matches)
    mby = {m.id: m for m in matches}
    tby = {t.id: t for t in tickets}
    parsed = {
        t.id: (p if (p := parse(t, idx)).how == "parser" else extract_vague(t, idx, cfg["ticket_parse_error"], seed))
        for t in tickets
    }
    groups = merge(list(parsed.values()))
    inv = SimInvestigator(prod["model"], cfg, seed)
    operators = sorted({t.operator for t in tickets})
    wanted: dict[str, str | None] = {
        "many_tickets": None,
        "open_error": None,
        "own_goal": None,
        "injection": None,
        "stands": None,
        "open_field": None,
    }
    out: list[dict[str, Any]] = []
    for key, tids in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if key.startswith("unresolved"):
            continue
        first = min((tby[x] for x in tids), key=lambda x: x.ts)
        p = parsed[first.id]
        if not p.market or not p.match_id:
            continue
        m = mby[p.match_id]
        res = resolve(
            m,
            p.market,
            key,
            run_samples(inv, m, p.market, prod["samples"]),
            prod["samples"],
            cfg,
            m.end_ts + S.world["settlement_delay_min"],
            first.ts,
        )
        kind = None
        if wanted["many_tickets"] is None and len(tids) >= 8:
            kind = "many_tickets"
        elif wanted["open_error"] is None and res.category == "resettle_open_error":
            kind = "open_error"
        elif wanted["own_goal"] is None and "first_scorer" in m.hard_keys and p.market.kind == "first_goalscorer":
            kind = "own_goal"
        elif wanted["injection"] is None and any(tby[x].injection for x in tids):
            kind = "injection"
        elif wanted["open_field"] is None and res.consensus.open:
            kind = "open_field"
        elif wanted["stands"] is None and res.category == "settlement_stands" and len(tids) >= 2:
            kind = "stands"
        if kind is None:
            continue
        wanted[kind] = key
        replies = []
        for tid in tids[:6]:
            t = tby[tid]
            draft = draft_reply(t, res, [tby[x].operator for x in tids if x != tid], cfg, seed)
            problem = check_reply(draft, t, res, operators)
            replies.append(
                {
                    "operator": t.operator,
                    "lang": t.lang,
                    "ticket": t.text,
                    "untrusted": looks_like_injection(t.text),
                    "guard": problem,
                    "reply": template_reply(t, res) if problem else draft,
                }
            )
        out.append(
            {
                "kind": kind,
                "key": key,
                "match": m.name,
                "sport": m.sport,
                "market": p.market.kind,
                "selection": p.market.selection.replace("|", " "),
                "tickets": len(tids),
                "operators": len({tby[x].operator for x in tids}),
                "category": res.category,
                "outcome": res.outcome,
                "truth": first.truth_outcome,
                "rule": res.rule,
                "eligible": Gate.eligible(res),
                "slots": [
                    {
                        "slot": k,
                        "value": s.value,
                        "line": s.line,
                        "agreement": round(s.agreement, 2),
                        "rejected": s.rejected,
                    }
                    for k, s in res.consensus.slots.items()
                ],
                "feed": [
                    {
                        "stat": k,
                        "rows": [
                            {"value": repr(v), "row": row, "minutes_after_end": round(ts - m.end_ts, 1)}
                            for ts, v, row in m.feed.get(k, [])
                        ],
                    }
                    for k in keys_for(p.market)
                ],
                "replies": replies,
            }
        )
        if len(out) >= limit:
            break
    return out


def write_snapshot(results: dict[str, Any], path: Path) -> None:
    keep = {
        k: results[k]
        for k in (
            "seeds",
            "config_hash",
            "generated",
            "weeks_live",
            "designs",
            "drift",
            "weekly",
            "engagement",
            "release_gate_accuracy",
            "suite",
        )
    }
    keep["release_gates"] = [g for g in results["release_gates"] if g["seed"] == results["seeds"][0]]
    keep["gate_history"] = [g for g in results["gate_history"] if g["seed"] == results["seeds"][0]]
    keep["cases"] = case_files(results["seeds"][0], 10)
    keep["rulebook"] = settings().rulebook
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(keep, default=str))
