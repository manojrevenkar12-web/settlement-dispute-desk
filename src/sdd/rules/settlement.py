"""
Settlement in code. The rulebook in config/rulebook.md is the source; every outcome
here cites the rule it applies. Models never compute an outcome.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Market:
    match_id: str
    kind: str
    selection: str
    line: float | None = None


RULE_FOR = {
    "match_result": "R1",
    "total_goals": "R5",
    "first_goalscorer": "R2",
    "total_corners": "R4",
    "player_booked": "R3",
    "set1_winner": "R6",
    "player_points": "R7",
}


def keys_for(m: Market) -> list[str]:
    """The stats an outcome depends on."""
    if m.kind in ("match_result", "total_goals"):
        return ["reg_goals_home", "reg_goals_away"]
    if m.kind == "first_goalscorer":
        return ["first_scorer", f"played:{m.selection}"]
    if m.kind == "total_corners":
        return ["corners"]
    if m.kind == "player_booked":
        return [f"booked:{m.selection}", f"played:{m.selection}"]
    if m.kind == "set1_winner":
        return ["set1_winner"]
    if m.kind == "player_points":
        player = m.selection.split("|")[0]
        return [f"points:{player}", f"played:{player}"]
    raise ValueError(f"unknown market {m.kind}")


def settle(m: Market, stats: dict[str, Any]) -> str:
    """win, lose or void. A missing stat makes the outcome 'unknown'."""
    if any(stats.get(k) is None for k in keys_for(m)):
        return "unknown"
    if m.kind == "match_result":
        h, a = stats["reg_goals_home"], stats["reg_goals_away"]
        result = "home" if h > a else "away" if a > h else "draw"
        return "win" if result == m.selection else "lose"
    if m.kind == "total_goals":
        total = stats["reg_goals_home"] + stats["reg_goals_away"]
        over = total > (m.line or 0)
        return "win" if over == (m.selection == "over") else "lose"
    if m.kind == "first_goalscorer":
        if not stats[f"played:{m.selection}"]:
            return "void"
        return "win" if stats["first_scorer"] == m.selection else "lose"
    if m.kind == "total_corners":
        over = stats["corners"] > (m.line or 0)
        return "win" if over == (m.selection == "over") else "lose"
    if m.kind == "player_booked":
        if not stats[f"played:{m.selection}"]:
            return "void"
        return "win" if stats[f"booked:{m.selection}"] else "lose"
    if m.kind == "set1_winner":
        if stats["set1_winner"] == "void":
            return "void"
        return "win" if stats["set1_winner"] == m.selection else "lose"
    if m.kind == "player_points":
        player, side = m.selection.split("|")
        if not stats[f"played:{player}"]:
            return "void"
        over = stats[f"points:{player}"] > (m.line or 0)
        return "win" if over == (side == "over") else "lose"
    raise ValueError(m.kind)
