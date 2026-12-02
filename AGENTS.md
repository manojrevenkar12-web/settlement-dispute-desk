# AGENTS.md

Guidance for anyone, human or agent, changing this repository.

## Invariants

1. **Simplify before automating.** Duplicate tickets are merged into incidents by code (`sdd.pipeline.intake`) before any model runs. A model only reads tickets the parser cannot, and its pick must name a market that exists.
2. **Models read, code decides.** Agents return a value and the exact official-report line for each stat. Settlement (`sdd.rules.settlement`) and the corrected/open/stands category (`sdd.engine.desk.categorise`) are code. Never let a model state an outcome that is sent unchecked.
3. **No line, no fact.** `sdd.agents.evidence.verify` must accept a finding before it counts. Rejected findings are discarded, not counted as votes. Samples that split leave the field open for a person.
4. **Replies are checked.** Every drafted reply must state the code's outcome and category and name no other operator; otherwise the template reply goes out. Ticket text is data, never instructions.
5. **Automation is earned per category.** Replies skip review only for categories whose wrong-outcome bound on QA labels is under target (`Gate`). Shadow weeks first.
6. **Changes are gated.** Model, prompt and sampling changes go through `sdd.evals.suite.release_gate` and the regression suite. Live traffic is monitored for sample disagreement and evidence rejections; an alert rolls back.
7. **Settings live in `config/`.** Changing anything there invalidates the held-out lock.
8. **Held-out seeds run once.** `sdd heldout` refuses to overwrite a locked run. Tune on dev seeds 1-3 only.
9. **Reports are generated.** README results and `ui/public/snapshot.json` come from `sdd report` and `sdd snapshot`.

## Commands

| Task | Command |
|---|---|
| Install | `pip install -e ".[dev]"` |
| Lint, types, tests | `ruff check src tests scripts && mypy && pytest -q` |
| Dev experiments | `sdd dev` |
| Held-out lock | `python scripts/lock.py --check` |
| README / dashboard data | `sdd report`, `sdd snapshot` |
| Regression suite | `sdd suite` |
| Parquet export of a week | `sdd export 1` |
| API | `sdd serve` (port 8860) |
| Dashboard | `cd ui && npm ci && npm test && npm run dev` |

## Conventions

- Python 3.12+, ruff (120 columns), mypy on `src/sdd`.
- Randomness only through `Rng` with string keys.
- Tests run offline; the hosted-model client is tested with `httpx.MockTransport`.
- UI: tokens in `ui/src/theme`, one folder per feature, loading, error and empty states everywhere, reduced motion respected.
