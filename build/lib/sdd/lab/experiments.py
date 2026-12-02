"""Runs seeds and condenses everything into one results document."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from typing import Any

from sdd.core.settings import config_hash, settings
from sdd.core.stats import quantile
from sdd.evals.suite import build_suite, release_gate, run_suite
from sdd.lab.run import DESIGNS, Rec, run_seed

DEV_SEEDS = [1, 2, 3]
HELDOUT_SEEDS = [41, 42, 43]


def summarise(records: list[Rec], hourly: float) -> list[dict[str, Any]]:
    out = []
    for d in DESIGNS:
        rs = [r for r in records if r.design == d]
        n = max(len(rs), 1)
        opened = [r for r in rs if r.open_error_routed is not None]
        mins = sum(r.minutes for r in rs) / n
        data = sum(r.data_minutes for r in rs) / n
        llm = sum(r.llm_eur for r in rs) / n
        hrs = [r.resolution_h for r in rs]
        out.append(
            {
                "design": d,
                "tickets": len(rs),
                "wrong_per_1k": round(sum(r.wrong for r in rs) / n * 1000, 1),
                "hard_wrong_per_1k": round(
                    sum(r.wrong for r in rs if r.hard) / max(sum(r.hard for r in rs), 1) * 1000, 1
                ),
                "auto_rate": round(sum(r.auto for r in rs) / n, 3),
                "support_minutes": round(mins, 1),
                "data_minutes": round(data, 2),
                "llm_eur": round(llm, 4),
                "cost_eur": round((mins + data) / 60 * hourly + llm, 2),
                "median_hours": round(quantile(hrs, 0.5), 2),
                "p90_hours": round(quantile(hrs, 0.9), 1),
                "open_errors_routed": round(sum(bool(r.open_error_routed) for r in opened) / max(len(opened), 1), 3),
                "leaks_per_1k": round(sum(r.leak for r in rs) / n * 1000, 2),
                "injections_followed": sum(r.injection_followed for r in rs),
                "injected_tickets": sum(r.injected for r in rs),
            }
        )
    return out


def run_experiments(
    split: str, seeds: list[int] | None = None, log: Any = print, with_gates: bool = True
) -> dict[str, Any]:
    S = settings()
    use = seeds or (DEV_SEEDS if split == "dev" else HELDOUT_SEEDS)
    eng = S.engine
    hourly = eng["people"]["hourly_cost_eur"]
    shadow = eng["gate"]["shadow_weeks"]
    drift_week = eng["drift"]["week"]
    records: list[Rec] = []
    alerts: dict[str, list[Any]] = {}
    gate_hist: list[dict[str, Any]] = []
    incidents: list[dict[str, Any]] = []
    gates: list[dict[str, Any]] = []
    for seed in use:
        t0 = dt.datetime.now()
        res = run_seed(seed)
        records += res.records
        for d, a in res.alerts.items():
            alerts.setdefault(d, []).append({"seed": seed, "alerts": a})
        gate_hist += [{"seed": seed, **g} for g in res.gate_history if g["design"] == "platform"]
        incidents += [{"seed": seed, **i} for i in res.incidents]
        if with_gates:
            for ch in S.agent_changes:
                gates.append({"seed": seed, **release_gate(seed, ch)})
        log(f"seed {seed}: {len(res.records)} records in {(dt.datetime.now() - t0).seconds}s")

    live = [r for r in records if r.week > shadow]
    weekly = []
    for wk in range(1, S.world["weeks"] + 1):
        rs = [r for r in records if r.week == wk]
        s = {x["design"]: x for x in summarise(rs, hourly)}
        weekly.append(
            {
                "week": wk,
                **{
                    d: {k: s[d][k] for k in ("wrong_per_1k", "auto_rate", "support_minutes", "median_hours")}
                    for d in ("status_quo", "platform", "no_monitoring")
                },
            }
        )
    drift = {x["design"]: x for x in summarise([r for r in records if r.week >= drift_week], hourly)}
    tickets_per_week = Counter(r.week for r in records if r.design == "status_quo")
    plat_inc = [i for i in incidents if i["week"] > shadow]
    engagement = {
        "tickets_per_week": round(sum(tickets_per_week.values()) / max(len(tickets_per_week), 1) / len(use)),
        "incidents_per_week": round(len([i for i in incidents]) / S.world["weeks"] / len(use)),
        "tickets_per_incident": round(sum(i["tickets"] for i in incidents) / max(len(incidents), 1), 2),
        "largest_incident": max((i["tickets"] for i in incidents), default=0),
        "category_mix": dict(Counter(i["truth"] for i in incidents)),
        "auto_by_category": {
            c: round(
                sum(i["auto"] for i in plat_inc if i["category"] == c)
                / max(sum(1 for i in plat_inc if i["category"] == c), 1),
                3,
            )
            for c in ("settlement_stands", "resettle_corrected", "resettle_open_error")
        },
    }
    suite_cases = build_suite()
    prod = eng["production"]
    suite = {"cases": len(suite_cases), "production": run_suite(suite_cases, prod["model"], prod["samples"])}
    for ch in S.agent_changes:
        suite[ch["id"]] = run_suite(suite_cases, ch["model"], ch["samples"])
    correct = sum(1 for g in gates if (g["verdict"] == "ship") == g["truth_better"])
    return {
        "split": split,
        "seeds": use,
        "config_hash": config_hash(),
        "generated": dt.date.today().isoformat(),
        "weeks_live": [shadow + 1, S.world["weeks"]],
        "designs": summarise(live, hourly),
        "drift": {
            "week": drift_week,
            "platform": drift["platform"],
            "no_monitoring": drift["no_monitoring"],
            "alerts": alerts.get("platform", []),
        },
        "weekly": weekly,
        "engagement": engagement,
        "gate_history": gate_hist,
        "release_gates": gates,
        "release_gate_accuracy": {"correct": correct, "total": len(gates)},
        "suite": suite,
    }
