# Engagement: operator settlement disputes

How a forward-deployed engineer would frame this work with the operator support desk before building anything. The timings and error rates are the assumptions in `config/engine.yaml`, not measurements.

## As-is

1. An operator opens a ticket: a market settled from the live feed, and their customers say it was wrong.
2. A support agent reads it, finds the match and market, checks the feed history, reads the official match report, applies the rulebook and replies. About 22 minutes per ticket.
3. If the feed is still wrong, the agent asks the data team to fix it (about 30 minutes there).
4. Every operator who settled on the same wrong stat opens their own ticket, and each one is worked from scratch. One feed problem brings 1.77 tickets on average and up to about 20.

**Problems found**

- Waiting time comes from duplicates, not hard cases: the queue holds many copies of the same question.
- People make predictable mistakes: checking a stale feed value (4% of investigations), applying the wrong rule (2%), misreading the report (1.5%), and 8% on hard cases such as own goals and extra time.
- Answers are not traceable: a reply says "settlement stands" without the line from the report behind it.

## To-be

1. **Code merges duplicates** by match, market and selection into one incident (no model).
2. **Models read**: the official report, with the exact line quoted for each stat; tickets the parser cannot read; the reply in the operator's language.
3. **Code decides**: settlement by rules R1–R8, and whether the feed was corrected, is still wrong, or was right.
4. **People review** every incident in the two shadow weeks, every case the evidence cannot settle, and every category not yet certified. A prepared case takes about 5 minutes to check (12 if some fields are left open).
5. **The data team** gets still-wrong feed errors with the evidence attached (about 8 minutes instead of 30).

## Success criteria, agreed before building

| Measure | Target |
|---|---|
| Wrong outcomes told to operators | below the status quo, with a 95% bound under 2% for any category answered without review |
| Median time to answer | under one hour |
| Support minutes per ticket | under a quarter of today's |
| Still-wrong feed errors reaching the data team | at least as many as today |
| Tickets that try to instruct the model | none followed |

## Hand-over

- `SKILLS.md` covers the runbooks: changing the model, prompt or sampling (release gate and regression suite), adding a market type, and connecting a hosted model.
- The support lead owns which categories may skip review; the gate only says when a category is eligible.
- The data team owns feed fixes; the desk only routes evidence to them.
