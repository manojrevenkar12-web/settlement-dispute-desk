from sdd.agents.evidence import consensus, verify
from sdd.agents.investigate import Finding, Run, SimInvestigator, slots_for, truth_for
from sdd.core.settings import settings
from sdd.rules.settlement import Market, settle
from sdd.world.sim import generate_week

W = settings().world


def week(seed=5, w=1):
    return generate_week(seed, w, W)


def test_settlement_rules():
    stats = {
        "reg_goals_home": 1,
        "reg_goals_away": 1,
        "first_scorer": "A",
        "played:A": True,
        "played:B": False,
        "corners": 10,
        "booked:A": True,
        "booked:B": False,
        "set1_winner": "void",
        "points:C": 15,
        "played:C": True,
    }
    assert settle(Market("m", "match_result", "draw"), stats) == "win"
    assert settle(Market("m", "total_goals", "over", 2.5), stats) == "lose"
    assert settle(Market("m", "first_goalscorer", "A"), stats) == "win"
    assert settle(Market("m", "first_goalscorer", "B"), stats) == "void"
    assert settle(Market("m", "total_corners", "over", 9.5), stats) == "win"
    assert settle(Market("m", "player_booked", "B"), stats) == "void"
    assert settle(Market("m", "set1_winner", "X"), stats) == "void"
    assert settle(Market("m", "player_points", "C|over", 14.5), stats) == "win"
    assert settle(Market("m", "match_result", "home"), {}) == "unknown"


def test_every_true_answer_passes_the_evidence_checks():
    matches, tickets = week()
    mby = {m.id: m for m in matches}
    n = 0
    for t in tickets:
        m = mby[t.match_id]
        for s in slots_for(t.market):
            v, line, _ = truth_for(m, s)
            assert verify(Finding(s, v, line, 0.9), m) is None, (s, v, line)
            n += 1
    assert n > 200


def test_evidence_checks_reject_invented_and_contradicted_lines():
    matches, _tickets = week()
    m = next(m for m in matches if m.sport == "football")
    line = next(x for x in m.report if x.startswith("Corners taken"))
    true = m.official["corners"]
    assert verify(Finding("corners", true, line, 0.9), m) is None
    assert verify(Finding("corners", true + 1, line, 0.9), m) == "corner count not on the line"
    assert verify(Finding("corners", true, "Corners taken: 99", 0.9), m) == "line not in the official report"
    summary = next(x for x in m.report if x.startswith("Yellow cards in regular time"))
    someone = next(p for p, v in m.official.items() if p.startswith("booked:") and not v).split(":", 1)[1]
    assert verify(Finding(f"booked:{someone}", True, summary, 0.9), m) == "card summary contradicts the value"


def test_consensus_needs_two_surviving_samples_and_ignores_rejected_ones():
    matches, tickets = week()
    t = next(t for t in tickets if t.market.kind == "total_corners")
    m = next(x for x in matches if x.id == t.match_id)
    v, line, _ = truth_for(m, "corners")
    good = Run([Finding("corners", v, line, 0.9)], 1, 1, 1.0)
    bad = Run([Finding("corners", v + 3, "made up line", 0.9)], 1, 1, 1.0)
    c = consensus(m, [good, good, bad], 3)
    assert c.slots["corners"].value == v and c.slots["corners"].agreement == 1.0
    assert c.slots["corners"].rejected == ["line not in the official report"]
    c2 = consensus(m, [good, bad, bad], 3)
    assert c2.slots["corners"].value is None and c2.open == ["corners"]


def test_simulated_model_has_systematic_errors_that_samples_repeat():
    matches, tickets = week(seed=8)
    inv = SimInvestigator("small-fast", settings().models["small-fast"], 8)
    repeated = 0
    for t in tickets:
        m = next(x for x in matches if x.id == t.match_id)
        runs = [inv.investigate(m, t.market, i) for i in range(3)]
        for s in slots_for(t.market):
            vals = [next(f.value for f in r.findings if f.slot == s) for r in runs]
            if len(set(map(repr, vals))) == 1 and vals[0] != truth_for(m, s)[0]:
                repeated += 1
    assert repeated > 0
