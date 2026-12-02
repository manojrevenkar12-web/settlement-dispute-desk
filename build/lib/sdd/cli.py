"""sdd dev | heldout [--force] | report | snapshot | suite | export | serve"""

from __future__ import annotations

import json
import sys

from sdd.core.settings import ROOT

RESULTS = ROOT / "results"


def _save(name: str, data: object) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(data, indent=1, default=str) + "\n")


def _load(name: str) -> dict:
    p = RESULTS / name
    if not p.exists():
        sys.exit(f"{p} not found; run the matching command first")
    return json.loads(p.read_text())


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "help"
    if cmd == "dev":
        from sdd.lab.experiments import run_experiments

        r = run_experiments("dev", log=lambda s: print(s, file=sys.stderr))
        _save("dev.json", r)
        for d in r["designs"]:
            print(d)
    elif cmd == "heldout":
        if (RESULTS / "heldout.lock.json").exists() and "--force" not in args:
            sys.exit("held-out results are locked: they were run once")
        from sdd.lab.experiments import run_experiments

        _save("heldout.json", run_experiments("heldout", log=lambda s: print(s, file=sys.stderr)))
        print("results/heldout.json written; run `python scripts/lock.py` once to seal it", file=sys.stderr)
    elif cmd == "report":
        from sdd.lab.report import write_readme

        write_readme(_load("heldout.json"))
    elif cmd == "snapshot":
        from sdd.lab.snapshot import write_snapshot

        write_snapshot(_load("heldout.json"), ROOT / "ui" / "public" / "snapshot.json")
    elif cmd == "suite":
        from sdd.core.settings import settings
        from sdd.evals.suite import build_suite, run_suite

        prod = settings().engine["production"]
        print(json.dumps(run_suite(build_suite(), prod["model"], prod["samples"]), indent=1))
    elif cmd == "export":
        from sdd.core.settings import settings
        from sdd.pipeline.store import Store
        from sdd.world.sim import generate_week

        week = int(args[1]) if len(args) > 1 else 1
        matches, tickets = generate_week(7, week, settings().world)
        st = Store()
        st.load(matches, tickets, {t.id: t.incident for t in tickets})
        for p in st.export(ROOT / "data" / f"week={week:02d}"):
            print(p)
    elif cmd == "serve":
        import os

        import uvicorn

        from sdd.api.app import create_app

        uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8860")))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
