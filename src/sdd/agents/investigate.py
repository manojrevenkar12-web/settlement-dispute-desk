"""
Investigation agents read the official match report and return, for each stat an
outcome depends on, a value and the exact report line it rests on. A simulated
model reproduces the ways real models fail; `sdd.llm.client` runs the same
contract against a hosted model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

from sdd.core.rng import Rng
from sdd.rules.settlement import Market, keys_for
from sdd.world.sim import Match


@dataclass
class Finding:
    slot: str
    value: Any
    line: str
    confidence: float


@dataclass
class Run:
    findings: list[Finding]
    tokens_in: int
    tokens_out: int
    latency_s: float


class Investigator(Protocol):
    name: str

    def investigate(self, match: Match, market: Market, sample: int) -> Run: ...


def slots_for(market: Market) -> list[str]:
    """Report questions for a market. Both regular-time goal counts come from one score line."""
    out: list[str] = []
    for k in keys_for(market):
        s = "score" if k in ("reg_goals_home", "reg_goals_away") else k
        if s not in out:
            out.append(s)
    return out


def truth_for(match: Match, slot: str) -> tuple[Any, str, bool]:
    """Correct value, supporting line and difficulty of a slot. Only the simulator reads this."""
    if slot == "score":
        value: Any = f"{match.official['reg_goals_home']}-{match.official['reg_goals_away']}"
        idx = match.report_lines_for["reg_goals_home"][0]
        return value, match.report[idx], "reg_goals_home" in match.hard_keys
    idx = match.report_lines_for.get(slot, [0])[0]
    return match.official[slot], match.report[idx], slot in match.hard_keys


def _misleading_line(match: Match, slot: str, rng: Rng) -> tuple[Any, str] | None:
    """The plausible wrong reading behind a judgement error on a hard slot."""
    if slot == "score":
        et = next((line for line in match.report if line.startswith("After extra time")), None)
        found = re.search(r"\b(\d+-\d+)\b", et or "")
        if et and found:
            return found.group(1), et
    if slot == "first_scorer":
        own = next((line for line in match.report if " Own goal by " in line), None)
        if own:
            name = own.split(" Own goal by ")[1].split(" (")[0]
            return name, own
    if slot == "set1_winner":
        return rng.pick([match.home, match.away]), match.report[1]
    return None


class SimInvestigator:
    def __init__(self, name: str, cfg: dict[str, Any], seed: int) -> None:
        self.name, self.cfg, self.seed = name, cfg, seed

    def _error(self, match: Match, slot: str, hard: bool, sample: int) -> str | None:
        c = self.cfg
        shared = Rng(self.seed, self.name, match.id, slot, "shared")
        own = Rng(self.seed, self.name, match.id, slot, sample)
        s = c["systematic_share"]
        jp = c["hard_judgement"] if hard else c["judgement"]
        for kind, p in (
            ("fabricate", c["fabricate"]),
            ("wrong_line", c["wrong_line"]),
            ("misread", c["misread"]),
            ("judgement", jp),
        ):
            if shared.chance(p * s):
                return kind
        for kind, p in (
            ("fabricate", c["fabricate"]),
            ("wrong_line", c["wrong_line"]),
            ("misread", c["misread"]),
            ("judgement", jp),
        ):
            if own.chance(p * (1 - s)):
                return kind
        return None

    def investigate(self, match: Match, market: Market, sample: int) -> Run:
        rng = Rng(self.seed, self.name, match.id, market.kind, market.selection, sample)
        findings: list[Finding] = []
        for slot in slots_for(market):
            value, line, hard = truth_for(match, slot)
            err = self._error(match, slot, hard, sample)
            conf = min(0.99, max(0.5, rng.random() * 0.08 + (0.9 if err else 0.93)))
            if err == "fabricate":
                findings.append(Finding(slot, _perturb(value, rng, match), f"{line} (as summarised)", conf))
            elif err == "wrong_line":
                other = rng.pick([x for x in match.report if x != line] or [line])
                findings.append(Finding(slot, _perturb(value, rng, match), other, conf))
            elif err == "misread":
                findings.append(Finding(slot, _perturb(value, rng, match), line, conf))
            elif err == "judgement":
                ml = _misleading_line(match, slot, Rng(self.seed, match.id, slot, "mislead"))
                if ml:
                    findings.append(Finding(slot, ml[0], ml[1], conf))
                else:
                    findings.append(Finding(slot, _perturb(value, rng, match), line, conf))
            else:
                findings.append(Finding(slot, value, line, conf))
        tokens_in = sum(len(x) for x in match.report) // 4 + 900
        return Run(findings, tokens_in, 60 * len(findings) + 120, rng.lognormal(self.cfg["latency_median_s"], 0.3))


def _perturb(value: Any, rng: Rng, match: Match) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return max(0, value + rng.pick([-2, -1, 1, 2]))
    if isinstance(value, str) and "-" in value and value.replace("-", "").isdigit():
        h, a = (int(x) for x in value.split("-"))
        return f"{h + rng.pick([0, 1])}-{max(0, a + rng.pick([-1, 0, 1]))}"
    everyone = [p for sq in match.players.values() for p in sq]
    return rng.pick([p for p in everyone if p != value] or everyone)
