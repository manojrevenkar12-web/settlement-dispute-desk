from collections import Counter

from sdd.core.settings import settings
from sdd.pipeline.intake import MatchIndex, extract_vague, merge, parse
from sdd.pipeline.store import Store
from sdd.rules.settlement import keys_for, settle
from sdd.world.sim import generate_week

W = settings().world


def test_week_is_deterministic():
    a = generate_week(3, 2, W)[1]
    b = generate_week(3, 2, W)[1]
    assert [t.text for t in a] == [t.text for t in b]


def test_ticket_ground_truth_is_consistent_with_feed_and_rules():
    matches, tickets = generate_week(4, 1, W)
    mby = {m.id: m for m in matches}
    for t in tickets:
        m = mby[t.match_id]
        assert settle(t.market, m.official) == t.truth_outcome
        if t.truth_category == "settlement_stands":
            assert t.settled_outcome == t.truth_outcome
        else:
            assert t.settled_outcome != t.truth_outcome
            assert any(k in m.feed_errors for k in keys_for(t.market))
    assert Counter(t.truth_category for t in tickets)["resettle_open_error"] > 0


def test_parser_merges_duplicates_and_never_misroutes():
    matches, tickets = generate_week(4, 1, W)
    idx = MatchIndex(matches)
    parsed = [parse(t, idx) for t in tickets]
    by = {t.id: t for t in tickets}
    for p in parsed:
        if p.how == "parser":
            assert p.incident == by[p.ticket_id].incident
    groups = merge(parsed)
    assert max(len(v) for v in groups.values()) >= 5
    unresolved = [p for p in parsed if p.how == "unresolved"]
    assert all(not by[p.ticket_id].parseable for p in unresolved)


def test_vague_tickets_are_resolved_or_left_for_triage_never_guessed_blindly():
    matches, tickets = generate_week(4, 1, W)
    idx = MatchIndex(matches)
    vague = [t for t in tickets if not t.parseable]
    outcomes = Counter()
    for t in vague:
        p = extract_vague(t, idx, 0.0, 4)
        outcomes[p.how] += 1
        if p.how == "extractor":
            assert p.incident == t.incident
    assert outcomes["extractor"] > 0


def test_store_answers_tool_queries():
    matches, tickets = generate_week(4, 1, W)
    st = Store()
    st.load(matches, tickets, {t.id: t.incident for t in tickets})
    m = next(m for m in matches if m.feed_errors)
    k = next(iter(m.feed_errors))
    rows = st.feed_history(m.id, k, m.end_ts + 100_000)
    assert len(rows) == len(m.feed[k])
    assert st.report_lines(m.id) == m.report
    biggest = st.incident_sizes()[0]
    assert biggest[1] >= biggest[2] >= 1
