"""
Intake: turn free-text operator tickets into incident keys, so one feed problem is
investigated once no matter how many operators write in. Deterministic parsing
first; a model only for tickets the parser cannot read, and its answer is checked.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from sdd.rules.settlement import Market
from sdd.world.sim import MARKET_PHRASE, Match, Ticket, markets_for


@dataclass
class Parsed:
    ticket_id: str
    incident: str | None
    match_id: str | None
    market: Market | None
    how: str  # parser | extractor | unresolved


class MatchIndex:
    """Lookup of the week's matches and their markets by the words operators use."""

    def __init__(self, matches: list[Match]) -> None:
        self.by_name = {m.name.lower(): m for m in matches}
        self.by_id = {m.id: m for m in matches}
        self.markets = {m.id: markets_for(m) for m in matches}
        self.by_head: dict[str, list[Match]] = defaultdict(list)
        for m in matches:
            self.by_head[m.home.split()[0].lower()].append(m)
        self.phrase_to_kind = {
            phrase.lower(): kind for table in MARKET_PHRASE.values() for kind, phrase in table.items()
        }

    def market_in(self, m: Match, text: str) -> Market | None:
        # the match name itself contains player names in tennis; look for the selection elsewhere
        low = text.lower().replace(m.name.lower(), " ")
        kinds = {k for p, k in sorted(self.phrase_to_kind.items(), key=lambda x: -len(x[0])) if p in low}
        # market names contain words like "over/under"; remove them before looking for the selection
        for phrase in sorted(self.phrase_to_kind, key=len, reverse=True):
            low = low.replace(phrase, " ")
        cands = [mk for mk in self.markets[m.id] if mk.kind in kinds]
        best: Market | None = None
        best_len = -1
        for mk in cands:
            sel = mk.selection.replace("|", " ").lower()
            if re.search(rf"(?<!\w){re.escape(sel)}(?!\w)", low) and len(sel) > best_len:
                best, best_len = mk, len(sel)
        return best


def parse(t: Ticket, idx: MatchIndex) -> Parsed:
    low = t.text.lower()
    match = next((m for name, m in idx.by_name.items() if name in low), None)
    if match is None:
        return Parsed(t.id, None, None, None, "unresolved")
    mk = idx.market_in(match, t.text)
    if mk is None:
        return Parsed(t.id, None, match.id, None, "unresolved")
    return Parsed(t.id, f"{match.id}|{mk.kind}|{mk.selection}", match.id, mk, "parser")


def candidates_for_vague(t: Ticket, idx: MatchIndex) -> list[Match]:
    """Matches a vague reference ('the Halden game') could mean, by home-team name."""
    low = t.text.lower()
    out: list[Match] = []
    for head, ms in idx.by_head.items():
        if f"the {head} game" in low:
            out.extend(ms)
    return out


def merge(parsed: list[Parsed]) -> dict[str, list[str]]:
    """incident key -> ticket ids. Unresolved tickets stay on their own."""
    groups: dict[str, list[str]] = defaultdict(list)
    for p in parsed:
        groups[p.incident or f"unresolved|{p.ticket_id}"].append(p.ticket_id)
    return dict(groups)


def extract_vague(t: Ticket, idx: MatchIndex, parse_error: float, seed: int) -> Parsed:
    """Model fallback for tickets the parser cannot read. Its pick must name a market that exists."""
    from sdd.core.rng import Rng

    rng = Rng(seed, "extract", t.id)
    cands = [(m, idx.market_in(m, t.text)) for m in candidates_for_vague(t, idx)]
    cands = [(m, mk) for m, mk in cands if mk is not None]
    if len(cands) != 1:
        return Parsed(t.id, None, None, None, "unresolved")
    m, mk = cands[0]
    if rng.chance(parse_error):
        # the model names a different match; the check below rejects it unless the market exists there too
        other = rng.pick(list(idx.by_id.values()))
        omk = idx.market_in(other, t.text)
        if omk is None:
            return Parsed(t.id, None, None, None, "unresolved")
        m, mk = other, omk
    assert mk is not None
    return Parsed(t.id, f"{m.id}|{mk.kind}|{mk.selection}", m.id, mk, "extractor")
