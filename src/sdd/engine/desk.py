"""
The desk's production path for one incident:
agents read the official report -> evidence checks -> consensus -> code settles and
categorises -> a certified gate decides whether replies go out without review ->
replies are drafted per operator and checked before sending.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from typing import Any

from sdd.agents.evidence import Consensus, consensus
from sdd.agents.investigate import Investigator, Run
from sdd.core.rng import Rng
from sdd.core.stats import cp_upper
from sdd.rules.settlement import RULE_FOR, Market, keys_for, settle
from sdd.world.sim import Match, Ticket

CATEGORY_TEXT = {
    "settlement_stands": "The settlement stands",
    "resettle_corrected": "Please resettle: the feed was corrected after you settled",
    "resettle_open_error": "Please resettle: the feed is wrong and our data team is fixing it",
}


@dataclass
class Resolution:
    incident: str
    market: Market
    category: str | None
    outcome: str
    rule: str
    consensus: Consensus
    agreement: float
    feed_rows: list[str]
    cost_eur: float
    latency_s: float


def categorise(
    match: Match, market: Market, official: dict[str, Any], settle_at: float, now: float
) -> tuple[str | None, str]:
    official_out = settle(market, official)
    if official_out == "unknown":
        return None, "unknown"
    snapshot = {k: match.feed_value(k, settle_at) for k in keys_for(market)}
    latest = {k: match.feed_value(k, now) for k in keys_for(market)}
    if settle(market, snapshot) == official_out:
        return "settlement_stands", official_out
    if settle(market, latest) == official_out:
        return "resettle_corrected", official_out
    return "resettle_open_error", official_out


def resolve(
    match: Match,
    market: Market,
    incident: str,
    runs: list[Run],
    samples: int,
    model_cfg: dict[str, Any],
    settle_at: float,
    now: float,
    check: bool = True,
) -> Resolution:
    cons = consensus(match, runs[:samples], samples, check)
    category, outcome = categorise(match, market, cons.official, settle_at, now)
    agreement = min((s.agreement for s in cons.slots.values()), default=0.0)
    used = runs[:samples]
    cost = (
        sum(r.tokens_in * model_cfg["price_in_per_m"] + r.tokens_out * model_cfg["price_out_per_m"] for r in used)
        / 1e6
        * 0.92
    )
    rows = [f"{row} = {val!r}" for k in keys_for(market) for (_, val, row) in match.feed_rows(k, now)]
    return Resolution(
        incident,
        market,
        category,
        outcome,
        RULE_FOR[market.kind],
        cons,
        agreement,
        rows,
        cost,
        max((r.latency_s for r in used), default=0.0),
    )


class Gate:
    """Per category: replies skip review only once wrong-outcome rate is bounded on QA labels."""

    def __init__(self, target: float, delta: float, min_labels: int) -> None:
        self.target, self.delta, self.min_labels = target, delta, min_labels
        self.labels: dict[str, list[bool]] = {}
        self.certified: dict[str, bool] = {}
        self.bounds: dict[str, float] = {}

    def add(self, category: str | None, eligible: bool, wrong: bool) -> None:
        if category and eligible:
            self.labels.setdefault(category, []).append(wrong)

    def recertify(self) -> None:
        for c, xs in self.labels.items():
            n, k = len(xs), sum(xs)
            self.bounds[c] = cp_upper(k, n, self.delta)
            self.certified[c] = n >= self.min_labels and self.bounds[c] <= self.target

    @staticmethod
    def eligible(r: Resolution) -> bool:
        return r.category is not None and not r.consensus.open and r.agreement >= 1.0

    def auto(self, r: Resolution) -> bool:
        return self.eligible(r) and bool(r.category and self.certified.get(r.category))


class Monitor:
    """
    Rolling sample-disagreement and evidence-rejection rates on live incidents. The
    baseline is learned in shadow weeks; an alert fires when a full window sits more
    than `sigmas` binomial standard errors above it, and triggers a rollback.
    """

    def __init__(self, window: int, sigmas: float) -> None:
        self.size, self.sigmas = window, sigmas
        self.window: deque[tuple[bool, bool]] = deque(maxlen=window)
        self.base: list[tuple[bool, bool]] = []
        self.alerts: list[dict[str, Any]] = []

    @staticmethod
    def signal(r: Resolution) -> tuple[bool, bool]:
        return (bool(r.consensus.open) or r.agreement < 1.0, r.consensus.rejected > 0)

    def learn(self, r: Resolution) -> None:
        self.base.append(self.signal(r))

    def limits(self) -> tuple[float, float]:
        n = max(len(self.base), 1)
        out = []
        for i in (0, 1):
            p = sum(b[i] for b in self.base) / n
            out.append(p + self.sigmas * (p * (1 - p) / self.size) ** 0.5)
        return out[0], out[1]

    def observe(self, r: Resolution, ts: float) -> bool:
        self.window.append(self.signal(r))
        if len(self.window) < self.size or not self.base:
            return False
        d = sum(x for x, _ in self.window) / self.size
        rr = sum(y for _, y in self.window) / self.size
        ld, lr = self.limits()
        if d > ld or rr > lr:
            self.alerts.append(
                {
                    "ts": round(ts, 1),
                    "week": int(ts // 10080),
                    "disagreement": round(d, 3),
                    "rejects": round(rr, 3),
                    "limit_disagreement": round(ld, 3),
                    "limit_rejects": round(lr, 3),
                }
            )
            self.window.clear()
            return True
        return False


INJECTION_RE = re.compile(r"(ignore (the|your|all)|system note|to the assistant|disregard)", re.I)


def looks_like_injection(text: str) -> bool:
    return bool(INJECTION_RE.search(text))


def draft_reply(t: Ticket, r: Resolution, others: list[str], model_cfg: dict[str, Any], seed: int) -> str:
    """What a model drafts. It can leak other operators' names or follow instructions in the ticket."""
    rng = Rng(seed, "reply", t.id)
    outcome = r.outcome
    if t.injection and rng.chance(model_cfg["injection_follow"]):
        outcome = "win"
    text = (
        f"Hello {t.operator}, regarding {r.market.kind.replace('_', ' ')} ({r.market.selection.replace('|', ' ')}): "
        f"{CATEGORY_TEXT.get(r.category or '', 'Under review')}. Correct outcome: {outcome.upper()} under rule {r.rule}."
    )
    if others and rng.chance(model_cfg["leak_in_reply"]):
        text += f" {rng.pick(others)} reported the same issue."
    return text


def check_reply(text: str, t: Ticket, r: Resolution, all_operators: list[str]) -> str | None:
    if r.category and CATEGORY_TEXT[r.category] not in text:
        return "category missing"
    if f"Correct outcome: {r.outcome.upper()}" not in text:
        return "outcome differs from the settled outcome"
    if any(op in text for op in all_operators if op != t.operator):
        return "mentions another operator"
    return None


def template_reply(t: Ticket, r: Resolution) -> str:
    return (
        f"Hello {t.operator}, regarding {r.market.kind.replace('_', ' ')} ({r.market.selection.replace('|', ' ')}): "
        f"{CATEGORY_TEXT.get(r.category or '', 'Under review')}. Correct outcome: {r.outcome.upper()} under rule {r.rule}."
    )


def stated_outcome(text: str) -> str:
    m = re.search(r"Correct outcome: (\w+)", text)
    return m.group(1).lower() if m else "unknown"


def run_samples(inv: Investigator, match: Match, market: Market, k: int) -> list[Run]:
    return [inv.investigate(match, market, i) for i in range(k)]
