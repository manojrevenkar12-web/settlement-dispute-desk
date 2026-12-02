# SKILLS.md

## Take on a new department's queue (the forward-deployed loop)
1. Sit with the team; time each step of today's process and count duplicates in a week of tickets (`Store.incident_sizes`).
2. Write the as-is and to-be process and the success metrics before building (see `docs/engagement.md`).
3. Remove steps with code first (merging, lookups, rule application). Add a model only where reading or writing free text is the bottleneck.
4. Run in shadow for two weeks; let the gate certify categories on QA labels before anything skips review.

## Change the model, prompt or sampling
1. Add the variant to `config/models.yaml` and `config/agent_changes.yaml` on a branch.
2. `sdd dev`, then read the release-gate table and the regression suite by case type.
3. Ship only on `verdict: ship`.

## Add a market type
1. Add its rule to `config/rulebook.md` and its settlement to `sdd/rules/settlement.py` with `keys_for`.
2. Add evidence checks for any new stat in `sdd/agents/evidence.py`, and a test that every true answer passes.
3. Tag it in `sdd/evals/suite.py` if it has a hard case.

## Connect a real model
Set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` (optionally `SDD_MODEL`) and pass `HttpInvestigator.from_env()` to `create_app(investigator=...)`.

## Read a drift alert
1. An alert means sample disagreement or evidence rejections rose more than four standard errors above the shadow-week baseline over the last 150 incidents.
2. If a model changed, the desk has rolled back; run the regression suite (`sdd suite`) on the new version before trying it again through the release gate.
3. If no model changed, read the rejected findings first: a new report format or a new market phrase is the usual cause.
