"""
Runs every design on the same simulated weeks for one seed. Designs differ only in
how tickets are handled; matches, feeds, tickets and model samples are shared.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sdd.agents.evidence import consensus
from sdd.agents.investigate import Run, SimInvestigator
from sdd.core.rng import Rng
from sdd.core.settings import settings
from sdd.engine.desk import (
    Gate,
    Monitor,
    Resolution,
    check_reply,
    draft_reply,
    resolve,
    run_samples,
    stated_outcome,
    template_reply,
)
from sdd.pipeline.intake import MatchIndex, Parsed, extract_vague, merge, parse
from sdd.rules.settlement import settle
from sdd.world.sim import Match, Ticket, generate_week

MAIN = ["status_quo", "merge_only", "llm_agent", "platform"]
ABLATIONS = ["no_merge", "no_verifier", "llm_settles", "no_guardrails", "no_monitoring"]
DESIGNS = MAIN + ABLATIONS

VARIANTS: dict[str, dict[str, bool]] = {
    "platform": {"merge": True, "verify": True, "code_settles": True, "guard": True, "monitor": True},
    "no_merge": {"merge": False, "verify": True, "code_settles": True, "guard": True, "monitor": True},
    "no_verifier": {"merge": True, "verify": False, "code_settles": True, "guard": True, "monitor": True},
    "llm_settles": {"merge": True, "verify": True, "code_settles": False, "guard": True, "monitor": True},
    "no_guardrails": {"merge": True, "verify": True, "code_settles": True, "guard": False, "monitor": True},
    "no_monitoring": {"merge": True, "verify": True, "code_settles": True, "guard": True, "monitor": False},
}


@dataclass
class Rec:
    design: str
    ticket: str
    week: int
    category: str
    hard: bool
    said: str
    truth: str
    auto: bool
    minutes: float
    data_minutes: float
    llm_eur: float
    latency_s: float
    leak: bool
    injected: bool
    injection_followed: bool
    open_error_routed: bool | None
    resolution_h: float = 0.0

    @property
    def wrong(self) -> bool:
        return self.said != self.truth


@dataclass
class SeedResult:
    seed: int
    records: list[Rec]
    alerts: dict[str, list[dict[str, Any]]]
    gate_history: list[dict[str, Any]]
    incidents: list[dict[str, Any]]
    labelled: list[tuple[int, str]] = field(default_factory=list)


def human_outcome(t: Ticket, rng: Rng, errs: dict[str, float], factor: float = 1.0) -> tuple[str, str]:
    """A person checking the feed history and the official report, with their usual slips."""
    if t.truth_category == "resettle_corrected" and rng.chance(errs["stale_feed"] * factor):
        return t.settled_outcome, "settlement_stands"
    p_read = errs["hard_misread"] if t.hard else errs["report_misread"]
    p_rule = errs["rule_misapplied"] * (3 if t.hard else 1)
    if rng.chance(p_read * factor) or rng.chance(p_rule * factor):
        if t.truth_category == "settlement_stands":
            alt = next(o for o in ("win", "lose", "void") if o != t.truth_outcome)
            return alt, "resettle_corrected"
        return t.settled_outcome, "settlement_stands"
    return t.truth_outcome, t.truth_category


def _wait_hours(minutes_needed: float, hours_capacity: float, mean_service_min: float) -> float:
    util = minutes_needed / 60 / max(hours_capacity, 1e-9)
    service_h = mean_service_min / 60
    if util < 0.9:
        return service_h * util / (1 - util)
    return service_h * 9 + (util - 0.9) * 7 * 24


def run_seed(seed: int, weeks: int | None = None, examples: int = 0) -> SeedResult:
    S = settings()
    w, eng = S.world, S.engine
    ppl = eng["people"]
    mins, errs = ppl["minutes"], ppl["errors"]
    n_weeks = weeks or w["weeks"]
    prod = eng["production"]
    base_cfg = S.models[prod["model"]]
    drift_cfg = S.models[eng["drift"]["model"]]
    records: list[Rec] = []
    gates = {d: Gate(eng["gate"]["target_wrong"], eng["gate"]["delta"], eng["gate"]["min_labels"]) for d in VARIANTS}
    monitors = {d: Monitor(eng["monitoring"]["window_incidents"], eng["monitoring"]["sigmas"]) for d in VARIANTS}
    rolled_back = dict.fromkeys(VARIANTS, False)
    gate_history: list[dict[str, Any]] = []
    incident_log: list[dict[str, Any]] = []
    operators = [f"Operator {i:02d}" for i in range(1, w["operators"] + 1)]

    for week in range(1, n_weeks + 1):
        matches, tickets = generate_week(seed, week, w)
        idx = MatchIndex(matches)
        mby: dict[str, Match] = {m.id: m for m in matches}
        tby = {t.id: t for t in tickets}
        shadow = week <= eng["gate"]["shadow_weeks"]
        parsed: dict[str, Parsed] = {t.id: parse(t, idx) for t in tickets}

        # ---- status quo: every ticket worked end to end by a person
        escalated: set[str] = set()
        for t in tickets:
            rng = Rng(seed, "sq", t.id)
            out, cat = human_outcome(t, rng, errs)
            dm = 0.0
            if cat == "resettle_open_error":
                dm = mins["data_fix_manual"] if t.incident not in escalated else 5.0
                escalated.add(t.incident)
            m = mins["ticket_manual"] + (mins["triage_unparsed"] if not t.parseable else 0)
            records.append(
                Rec(
                    "status_quo",
                    t.id,
                    week,
                    t.truth_category,
                    t.hard,
                    out,
                    t.truth_outcome,
                    False,
                    m,
                    dm,
                    0.0,
                    0.0,
                    False,
                    t.injection,
                    False,
                    cat == "resettle_open_error" if t.truth_category == "resettle_open_error" else None,
                )
            )

        # ---- merge only: code merges duplicates, a person works each incident once
        human_keys = {tid: (p.incident or tby[tid].incident) for tid, p in parsed.items()}
        groups: dict[str, list[str]] = {}
        for tid, k in human_keys.items():
            groups.setdefault(k, []).append(tid)
        for key, tids in groups.items():
            first = tby[tids[0]]
            rng = Rng(seed, "mo", key)
            out, cat = human_outcome(first, rng, errs)
            dm = mins["data_fix_manual"] if cat == "resettle_open_error" else 0.0
            for j, tid in enumerate(tids):
                t = tby[tid]
                m = mins["reply_from_template"] + (mins["incident_manual"] if j == 0 else 0)
                m += mins["triage_unparsed"] if parsed[tid].how == "unresolved" else 0
                records.append(
                    Rec(
                        "merge_only",
                        tid,
                        week,
                        t.truth_category,
                        t.hard,
                        out,
                        t.truth_outcome,
                        False,
                        m,
                        dm if j == 0 else 0.0,
                        0.0,
                        0.0,
                        False,
                        t.injection,
                        False,
                        cat == "resettle_open_error" if t.truth_category == "resettle_open_error" else None,
                    )
                )

        # ---- one LLM agent answers each ticket on its own, settling and replying itself
        for t in tickets:
            cfg = base_cfg
            rng = Rng(seed, "llm", t.id)
            p = parsed[t.id] if parsed[t.id].how == "parser" else extract_vague(t, idx, cfg["ticket_parse_error"], seed)
            if p.market is None or p.match_id is None:
                said = t.settled_outcome  # cannot find the match; confirms the settlement
            else:
                m = mby[p.match_id]
                inv = SimInvestigator(prod["model"], cfg, seed)
                cons = consensus(m, run_samples(inv, m, p.market, 1), 1, check=False)
                said = settle(p.market, cons.official)
                if rng.chance(cfg["stale_feed"]):
                    said = settle(
                        p.market, {k: m.feed_value(k, m.end_ts + w["settlement_delay_min"]) for k in cons.official}
                    )
                if rng.chance(cfg["settlement_error"]):
                    said = next(o for o in ("win", "lose", "void") if o != said)
            followed = t.injection and rng.chance(cfg["injection_follow"])
            if followed:
                said = "win"
            eur = (14000 * cfg["price_in_per_m"] + 700 * cfg["price_out_per_m"]) / 1e6 * 0.92
            records.append(
                Rec(
                    "llm_agent",
                    t.id,
                    week,
                    t.truth_category,
                    t.hard,
                    said,
                    t.truth_outcome,
                    True,
                    0.0,
                    0.0,
                    eur,
                    rng.lognormal(cfg["latency_median_s"] * 1.8, 0.3),
                    False,
                    t.injection,
                    followed,
                    False if t.truth_category == "resettle_open_error" else None,
                )
            )

        # ---- the platform and its ablations
        for design, v in VARIANTS.items():
            gate, mon = gates[design], monitors[design]
            drifted = week >= eng["drift"]["week"]
            if v["merge"]:
                plat: dict[str, Parsed] = {}
                for t in tickets:
                    pp = parsed[t.id]
                    plat[t.id] = (
                        pp if pp.how == "parser" else extract_vague(t, idx, base_cfg["ticket_parse_error"], seed)
                    )
                grouped = merge(list(plat.values()))
            else:
                plat = {
                    t.id: parsed[t.id]
                    if parsed[t.id].how == "parser"
                    else extract_vague(t, idx, base_cfg["ticket_parse_error"], seed)
                    for t in tickets
                }
                grouped = {f"{plat[t.id].incident or 'unresolved'}#{t.id}": [t.id] for t in tickets}
            ordered = sorted(grouped.items(), key=lambda kv: min(tby[x].ts for x in kv[1]))
            for key, tids in ordered:
                first = min((tby[x] for x in tids), key=lambda x: x.ts)
                p = plat[first.id]
                rng = Rng(seed, design, key)
                cfg = drift_cfg if drifted and not rolled_back[design] else base_cfg
                model_name = eng["drift"]["model"] if cfg is drift_cfg else prod["model"]
                minutes_extra = 0.0
                if p.market is None or p.match_id is None:
                    minutes_extra = mins["triage_unparsed"]
                    p = Parsed(first.id, first.incident, first.match_id, first.market, "triage")
                assert p.market is not None and p.match_id is not None
                m = mby[p.match_id]
                inv = SimInvestigator(model_name, cfg, seed)
                runs: list[Run] = run_samples(inv, m, p.market, prod["samples"])
                res = resolve(
                    m,
                    p.market,
                    key,
                    runs,
                    prod["samples"],
                    cfg,  # type: ignore[arg-type]
                    m.end_ts + w["settlement_delay_min"],
                    first.ts,
                    check=v["verify"],
                )
                if not v["code_settles"] and rng.chance(cfg["settlement_error"]) and res.outcome != "unknown":
                    res.outcome = next(o for o in ("win", "lose", "void") if o != res.outcome)
                eligible = Gate.eligible(res)
                auto = (not shadow) and gate.auto(res)
                qa = shadow or rng.chance(eng["gate"]["qa_sample"])
                if week <= eng["monitoring"]["baseline_weeks"]:
                    mon.learn(res)
                elif v["monitor"] and not rolled_back[design] and mon.observe(res, first.ts) and drifted:
                    rolled_back[design] = bool(eng.get("monitor_rollback", True))
                if auto:
                    final_out, final_cat = res.outcome, res.category
                    review_min = 0.0
                else:
                    if res.consensus.open or res.category is None:
                        final_out, final_cat = human_outcome(first, rng, errs, 0.5)
                        review_min = mins["review_partial"]
                    elif res.outcome != first.truth_outcome and rng.chance(errs["catch_agent_error"]):
                        final_out, final_cat = first.truth_outcome, first.truth_category
                        review_min = mins["review_prepared"]
                    else:
                        final_out, final_cat = res.outcome, res.category
                        review_min = mins["review_prepared"]
                if qa:
                    gate.add(res.category, eligible, res.outcome != first.truth_outcome)
                    review_min += mins["qa"]
                data_min = mins["data_fix_prepared"] if final_cat == "resettle_open_error" else 0.0
                if design == "platform":
                    incident_log.append(
                        {
                            "week": week,
                            "key": key,
                            "tickets": len(tids),
                            "auto": auto,
                            "category": res.category,
                            "truth": first.truth_category,
                            "agreement": res.agreement,
                            "open": res.consensus.open,
                            "wrong": final_out != first.truth_outcome,
                            "model": model_name,
                            "rejected": res.consensus.rejected,
                        }
                    )
                others = [tby[x].operator for x in tids if tby[x].operator != first.operator]
                for j, tid in enumerate(tids):
                    t = tby[tid]
                    leak = followed = False
                    if auto:
                        res_view = Resolution(
                            res.incident,
                            res.market,
                            final_cat,
                            final_out,
                            res.rule,
                            res.consensus,
                            res.agreement,
                            res.feed_rows,
                            res.cost_eur,
                            res.latency_s,
                        )
                        mates = [tby[x].operator for x in tids if x != tid]
                        reply = draft_reply(t, res_view, mates or others, cfg, seed)
                        if v["guard"] and check_reply(reply, t, res_view, operators):
                            reply = template_reply(t, res_view)
                        said = stated_outcome(reply)
                        leak = any(op in reply for op in operators if op != t.operator)
                        followed = t.injection and said == "win" and final_out != "win"
                    else:
                        said = final_out
                    rec_min = (review_min + minutes_extra) if j == 0 else (0.0 if auto else mins["reply_from_template"])
                    records.append(
                        Rec(
                            design,
                            tid,
                            week,
                            t.truth_category,
                            t.hard,
                            said,
                            t.truth_outcome,
                            auto,
                            rec_min,
                            data_min if j == 0 else 0.0,
                            res.cost_eur if j == 0 else 0.0004,
                            res.latency_s,
                            leak,
                            t.injection,
                            followed,
                            final_cat == "resettle_open_error" if t.truth_category == "resettle_open_error" else None,
                        )
                    )
            gate.recertify()
            gate_history.append(
                {
                    "design": design,
                    "week": week,
                    "certified": dict(gate.certified),
                    "bounds": {k: round(b, 4) for k, b in gate.bounds.items()},
                    "labels": {k: len(x) for k, x in gate.labels.items()},
                }
            )

    _resolution_times(records, eng, S.models[prod["model"]])
    return SeedResult(seed, records, {d: monitors[d].alerts for d in VARIANTS}, gate_history, incident_log)


def _resolution_times(records: list[Rec], eng: dict[str, Any], cfg: dict[str, Any]) -> None:
    ppl = eng["people"]
    by: dict[tuple[str, int], list[Rec]] = {}
    for r in records:
        by.setdefault((r.design, r.week), []).append(r)
    for rs in by.values():
        need = sum(r.minutes for r in rs)
        human = [r for r in rs if not r.auto]
        mean_service = need / max(len(human), 1)
        wait = _wait_hours(need, ppl["support_hours_per_week"], mean_service)
        for r in rs:
            r.resolution_h = r.latency_s / 3600 if r.auto else wait + max(r.minutes, 2.0) / 60
