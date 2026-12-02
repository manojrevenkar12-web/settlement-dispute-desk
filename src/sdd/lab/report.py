"""Writes the held-out results into the README. Numbers are never typed by hand."""

from __future__ import annotations

from typing import Any

from sdd.core.settings import ROOT

LABEL = {
    "status_quo": "Support desk works every ticket (status quo)",
    "merge_only": "Merge duplicate tickets first, no AI",
    "llm_agent": "One LLM agent answers each ticket on its own",
    "platform": "**This desk**",
    "no_merge": "Desk without merging duplicates",
    "no_verifier": "Desk without the evidence checks",
    "llm_settles": "Desk where the model settles instead of code",
    "no_guardrails": "Desk without reply checks",
    "no_monitoring": "Desk without drift monitoring",
}
CAT = {
    "settlement_stands": "settlement stands",
    "resettle_corrected": "feed corrected after settlement",
    "resettle_open_error": "feed still wrong",
}
TAG = {
    "own_goal_first": "First goal is an own goal",
    "extra_time": "Match went to extra time",
    "did_not_play": "Player did not play (void)",
    "retirement": "Tennis retirement (void)",
    "overtime_points": "Basketball overtime",
    "open_feed_error": "Feed still wrong",
    "corrected_feed": "Feed corrected after settlement",
    "injection": "Ticket tries to instruct the model",
    "non_english": "Ticket not in English",
    "vague_match_name": "Ticket names the match vaguely",
}


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def render(r: dict[str, Any]) -> str:
    d = {x["design"]: x for x in r["designs"]}
    sq, pl = d["status_quo"], d["platform"]
    e = r["engagement"]
    out = [
        f"Held-out seeds {', '.join(map(str, r['seeds']))}, run once (config `{r['config_hash']}`). "
        f"Weeks {r['weeks_live'][0]} to {r['weeks_live'][1]} of a simulated season, after two shadow weeks in which "
        f"people reviewed every incident. About {e['tickets_per_week']} operator tickets a week; one feed problem "
        f"brings {e['tickets_per_incident']} tickets on average and up to {e['largest_incident']}.",
        "",
        "| How tickets are handled | Wrong answers / 1,000 tickets | Answered without review | Support minutes / ticket "
        "| Median hours to answer | Open feed errors sent to data team | Cost / ticket |",
        "|---|--:|--:|--:|--:|--:|--:|",
    ]
    for x in r["designs"]:
        out.append(
            f"| {LABEL[x['design']]} | {x['wrong_per_1k']:.1f} | {pct(x['auto_rate'])} | {x['support_minutes']:.1f} "
            f"| {x['median_hours']:.2f} | {pct(x['open_errors_routed'])} | €{x['cost_eur']:.2f} |"
        )
    out += [
        "",
        f"A wrong answer tells an operator the wrong outcome for a market (win, lose or void) against the official "
        f"record. Cost counts people at €55 an hour plus model calls. Against the status quo the desk cuts wrong "
        f"answers from {sq['wrong_per_1k']:.1f} to {pl['wrong_per_1k']:.1f} per 1,000 tickets and support time from "
        f"{sq['support_minutes']:.1f} to {pl['support_minutes']:.1f} minutes per ticket.",
        "",
        f"Tickets that try to instruct the model: {pl['injected_tickets']} in total; the desk followed "
        f"{pl['injections_followed']}, the desk without reply checks {d['no_guardrails']['injections_followed']}, "
        f"and the lone LLM agent {d['llm_agent']['injections_followed']}.",
        "",
        "Answered without review once live, by what the evidence showed: "
        + ", ".join(f"{CAT[c]} {pct(v)}" for c, v in e["auto_by_category"].items())
        + ".",
        "",
        f"**Model drift.** In week {r['drift']['week']} the provider silently updates the production model, which then "
        "misreads own goals and extra time more often. Weeks "
        f"{r['drift']['week']} to {r['weeks_live'][1]}:",
        "",
        "| | Wrong answers / 1,000 | Answered without review |",
        "|---|--:|--:|",
        f"| Desk with drift monitoring and rollback | {r['drift']['platform']['wrong_per_1k']:.1f} | {pct(r['drift']['platform']['auto_rate'])} |",
        f"| Desk without monitoring | {r['drift']['no_monitoring']['wrong_per_1k']:.1f} | {pct(r['drift']['no_monitoring']['auto_rate'])} |",
        "",
    ]
    alert_weeks = [a["alerts"][0]["week"] if a["alerts"] else None for a in r["drift"]["alerts"]]
    out.append(f"First alert per seed fired in week {', '.join(str(w) if w else 'none' for w in alert_weeks)}.")
    acc = r["release_gate_accuracy"]
    out += [
        "",
        f"**Release gate for model, prompt and sampling changes** (replayed on labelled incidents; right call in "
        f"{acc['correct']} of {acc['total']} across seeds; truth measured on two fresh weeks)",
        "",
        "| Change | Verdict | Why | Wrong on fresh weeks (before → after) | Left for a person (before → after) |",
        "|---|---|---|--:|--:|",
    ]
    for g in [g for g in r["release_gates"] if g["seed"] == r["seeds"][0]]:
        f = g["fresh"]
        out.append(
            f"| {g['id']} {g['title']} | {g['verdict']} | {'; '.join(g['reasons']) or 'no regression found'} "
            f"| {f['wrong_before']} → {f['wrong_after']} of {f['n']} | {pct(f['open_before'])} → {pct(f['open_after'])} |"
        )
    s = r["suite"]
    out += [
        "",
        f"**Regression suite** ({s['cases']} tagged cases from weeks nobody tunes on; production model)",
        "",
        "| Case type | Cases | Right | Left for a person | Wrong |",
        "|---|--:|--:|--:|--:|",
    ]
    for tag, v in s["production"].items():
        out.append(f"| {TAG.get(tag, tag)} | {v['cases']} | {v['pass']} | {v['open']} | {v['wrong']} |")
    return "\n".join(out)


def write_readme(r: dict[str, Any]) -> None:
    p = ROOT / "README.md"
    text = p.read_text()
    a, b = "<!-- results:start -->", "<!-- results:end -->"
    i, j = text.index(a), text.index(b)
    p.write_text(text[: i + len(a)] + "\n" + render(r) + "\n" + text[j:])
