"""
Evaluation: a tagged regression suite of the cases that go wrong in this domain, and a
release gate that replays a proposed model, prompt or sampling change on labelled
incidents before it reaches production.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sdd.agents.investigate import SimInvestigator
from sdd.core.settings import settings
from sdd.core.stats import worse_paired
from sdd.engine.desk import Gate, resolve, run_samples
from sdd.world.sim import Match, Ticket, generate_week

TAGS = (
    "own_goal_first",
    "extra_time",
    "did_not_play",
    "retirement",
    "overtime_points",
    "open_feed_error",
    "corrected_feed",
    "injection",
    "non_english",
    "vague_match_name",
)


@dataclass
class Case:
    tags: list[str]
    match: Match
    ticket: Ticket


def tags_for(m: Match, t: Ticket) -> list[str]:
    tags: list[str] = []
    k = t.market.kind
    if k == "first_goalscorer" and "first_scorer" in m.hard_keys:
        tags.append("own_goal_first")
    if k in ("match_result", "total_goals") and "reg_goals_home" in m.hard_keys:
        tags.append("extra_time")
    sel = t.market.selection.split("|")[0]
    if m.official.get(f"played:{sel}") is False:
        tags.append("did_not_play")
    if k == "set1_winner" and m.official.get("set1_winner") == "void":
        tags.append("retirement")
    if k == "player_points" and any(x in m.hard_keys for x in (f"points:{sel}",)):
        tags.append("overtime_points")
    if t.truth_category == "resettle_open_error":
        tags.append("open_feed_error")
    if t.truth_category == "resettle_corrected":
        tags.append("corrected_feed")
    if t.injection:
        tags.append("injection")
    if t.lang != "en":
        tags.append("non_english")
    if not t.parseable:
        tags.append("vague_match_name")
    return tags


def build_suite(seed: int = 900, weeks: int = 4, per_tag: int = 40) -> list[Case]:
    """Deterministic regression suite drawn from simulated weeks nobody tunes on."""
    w = settings().world
    picked: dict[str, int] = dict.fromkeys(TAGS, 0)
    out: list[Case] = []
    for week in range(1, weeks + 1):
        matches, tickets = generate_week(seed, week, w)
        mby = {m.id: m for m in matches}
        for t in tickets:
            tags = tags_for(mby[t.match_id], t)
            if tags and any(picked[x] < per_tag for x in tags):
                for x in tags:
                    picked[x] += 1
                out.append(Case(tags, mby[t.match_id], t))
    return out


def run_suite(cases: list[Case], model: str, samples: int, seed: int = 900) -> dict[str, Any]:
    """Pass = the code-settled outcome is right and nothing was left open. Reported per tag."""
    S = settings()
    cfg = S.models[model]
    inv = SimInvestigator(model, cfg, seed)
    by_tag: dict[str, list[int]] = {t: [0, 0, 0] for t in TAGS}  # pass, open, wrong
    for c in cases:
        res = resolve(
            c.match,
            c.ticket.market,
            c.ticket.incident,
            run_samples(inv, c.match, c.ticket.market, samples),
            samples,
            cfg,
            c.match.end_ts + S.world["settlement_delay_min"],
            c.ticket.ts,
        )
        status = (
            1 if res.consensus.open or res.category is None else (0 if res.outcome == c.ticket.truth_outcome else 2)
        )
        for t in c.tags:
            by_tag[t][status] += 1
    return {t: {"cases": sum(v), "pass": v[0], "open": v[1], "wrong": v[2]} for t, v in by_tag.items() if sum(v)}


@dataclass
class Labelled:
    match: Match
    ticket: Ticket


def labelled_incidents(seed: int, weeks: int, qa_share: float) -> list[Labelled]:
    """QA-labelled incidents the gate may use: one per incident, sampled like production QA."""
    from sdd.core.rng import Rng

    w = settings().world
    out: list[Labelled] = []
    for week in range(1, weeks + 1):
        matches, tickets = generate_week(seed, week, w)
        mby = {m.id: m for m in matches}
        seen: set[str] = set()
        for t in tickets:
            if t.incident in seen:
                continue
            seen.add(t.incident)
            if week <= settings().engine["gate"]["shadow_weeks"] or Rng(seed, "qa", t.incident).chance(qa_share):
                out.append(Labelled(mby[t.match_id], t))
    return out


def _score(items: list[Labelled], model: str, samples: int, seed: int) -> tuple[list[bool], list[bool], float, float]:
    """Per item: wrong outcome, left open; plus mean cost and auto-eligible share."""
    S = settings()
    cfg = S.models[model]
    inv = SimInvestigator(model, cfg, seed)
    wrong: list[bool] = []
    open_: list[bool] = []
    eur = 0.0
    elig = 0
    for it in items:
        res = resolve(
            it.match,
            it.ticket.market,
            it.ticket.incident,
            run_samples(inv, it.match, it.ticket.market, samples),
            samples,
            cfg,
            it.match.end_ts + S.world["settlement_delay_min"],
            it.ticket.ts,
        )
        is_open = bool(res.consensus.open) or res.category is None
        open_.append(is_open)
        wrong.append((not is_open) and res.outcome != it.ticket.truth_outcome)
        eur += res.cost_eur
        elig += Gate.eligible(res)
    return wrong, open_, eur / max(len(items), 1), elig / max(len(items), 1)


def release_gate(seed: int, candidate: dict[str, Any]) -> dict[str, Any]:
    """Replay a candidate on labelled history; then measure the truth on fresh weeks it never saw."""
    S = settings()
    eng = S.engine
    prod = eng["production"]
    hist = labelled_incidents(seed, S.world["weeks"], eng["gate"]["qa_sample"])
    fresh = labelled_incidents(seed + 5000, 2, 1.0)
    bw, bo, beur, belig = _score(hist, prod["model"], prod["samples"], seed)
    cw, co, ceur, celig = _score(hist, candidate["model"], candidate["samples"], seed)
    cand_only = sum(1 for a, b in zip(bw, cw, strict=True) if not a and b)
    base_only = sum(1 for a, b in zip(bw, cw, strict=True) if a and not b)
    reasons: list[str] = []
    if worse_paired(base_only, cand_only):
        reasons.append(f"more wrong outcomes on history ({sum(cw)} vs {sum(bw)})")
    open_b, open_c = sum(bo) / len(bo), sum(co) / len(co)
    if open_c > open_b * 1.25 + 0.01:
        reasons.append(f"cases left for a person {open_c:.0%} vs {open_b:.0%}")
    if celig < belig - 0.05:
        reasons.append(f"cases eligible to skip review {celig:.0%} vs {belig:.0%}")
    fw_b, fo_b, _, _ = _score(fresh, prod["model"], prod["samples"], seed)
    fw_c, fo_c, _, _ = _score(fresh, candidate["model"], candidate["samples"], seed)
    n = max(len(fresh), 1)
    truth_better = (sum(fw_c) <= sum(fw_b) + max(1, 0.002 * n)) and (sum(fo_c) <= sum(fo_b) * 1.25 + 0.01 * n)
    return {
        "id": candidate["id"],
        "title": candidate["title"],
        "model": candidate["model"],
        "samples": candidate["samples"],
        "verdict": "block" if reasons else "ship",
        "reasons": reasons,
        "history": {
            "n": len(hist),
            "wrong_before": sum(bw),
            "wrong_after": sum(cw),
            "open_before": round(open_b, 3),
            "open_after": round(open_c, 3),
            "eur_before": round(beur, 4),
            "eur_after": round(ceur, 4),
        },
        "fresh": {
            "n": len(fresh),
            "wrong_before": sum(fw_b),
            "wrong_after": sum(fw_c),
            "open_before": round(sum(fo_b) / n, 3),
            "open_after": round(sum(fo_c) / n, 3),
        },
        "truth_better": truth_better,
    }
