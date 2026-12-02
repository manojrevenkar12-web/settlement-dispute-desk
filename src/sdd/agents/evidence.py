"""
Evidence checks and consensus. A finding counts only if its line is in the official
report and that line actually supports the value. Samples that cannot agree become an
explicit open question for a person, never a guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sdd.agents.investigate import Finding, Run
from sdd.world.sim import Match


def verify(f: Finding, match: Match) -> str | None:
    """None if the finding is supported, otherwise the reason it is rejected."""
    line = f.line
    if line not in match.report:
        return "line not in the official report"
    s, v = f.slot, f.value
    if s == "score":
        return (
            None if isinstance(v, str) and re.search(rf"(^|\s){re.escape(v)}(\s|$)", line) else "score not on the line"
        )
    if s == "first_scorer":
        if v == "none":
            return None if line.startswith("No player scored") else "line does not say nobody scored"
        return (
            None
            if isinstance(v, str) and v in line and ("Goal" in line or "goal" in line)
            else "scorer not on a goal line"
        )
    if s == "corners":
        return None if line.startswith(f"Corners taken: {v} (") else "corner count not on the line"
    if s == "set1_winner":
        if v == "void":
            return None if "retired" in line else "line does not show a retirement"
        return None if line.startswith(f"Set 1: {v} won") else "winner not on the line"
    name = s.split(":", 1)[1]
    if s.startswith("booked:"):
        if not line.startswith("Yellow cards in regular time:"):
            return "not the card summary"
        return None if (name in line) == bool(v) else "card summary contradicts the value"
    if s.startswith("played:"):
        if name not in line:
            return "player not on the line"
        took_part = line.startswith(("Took part", "Points"))
        return None if took_part == bool(v) else "line contradicts the value"
    if s.startswith("points:"):
        if v == 0 and line == f"Did not play: {name}":
            return None
        return None if line == f"Points (including overtime): {name} {v}" else "points not on the line"
    return "unknown slot"


@dataclass
class Slot:
    slot: str
    value: Any
    agreement: float
    verified: int
    rejected: list[str] = field(default_factory=list)
    line: str | None = None


@dataclass
class Consensus:
    slots: dict[str, Slot]
    open: list[str]
    official: dict[str, Any]
    rejected: int
    total: int


def consensus(match: Match, runs: list[Run], samples: int, check: bool = True) -> Consensus:
    by_slot: dict[str, list[Finding]] = {}
    rejected: dict[str, list[str]] = {}
    n_rej = n_all = 0
    for r in runs:
        for f in r.findings:
            n_all += 1
            why = verify(f, match) if check else None
            if why:
                n_rej += 1
                rejected.setdefault(f.slot, []).append(why)
                continue
            by_slot.setdefault(f.slot, []).append(f)
    slots: dict[str, Slot] = {}
    names = {f.slot for r in runs for f in r.findings}
    for s in sorted(names):
        fs = by_slot.get(s, [])
        tally: dict[str, list[Finding]] = {}
        for f in fs:
            tally.setdefault(repr(f.value), []).append(f)
        ranked = sorted(tally.values(), key=len, reverse=True)
        enough = len(fs) >= min(2, samples)
        tie = len(ranked) > 1 and len(ranked[0]) == len(ranked[1])
        if ranked and enough and not tie:
            top = ranked[0]
            slots[s] = Slot(s, top[0].value, len(top) / len(fs), len(fs), rejected.get(s, []), top[0].line)
        else:
            slots[s] = Slot(s, None, 0.0, len(fs), rejected.get(s, []))
    official: dict[str, Any] = {}
    for s, sl in slots.items():
        if sl.value is None:
            continue
        if s == "score":
            h, a = (int(x) for x in str(sl.value).split("-"))
            official["reg_goals_home"], official["reg_goals_away"] = h, a
        else:
            official[s] = sl.value
    open_ = [s for s, sl in slots.items() if sl.value is None]
    return Consensus(slots, open_, official, n_rej, n_all)
