import { pct } from "../../lib/format";
import type { Snapshot } from "../../lib/types";
import styles from "./Gates.module.css";

const TAG: Record<string, string> = {
  own_goal_first: "First goal is an own goal", extra_time: "Match went to extra time", did_not_play: "Player did not play",
  retirement: "Tennis retirement", overtime_points: "Basketball overtime", open_feed_error: "Feed still wrong",
  corrected_feed: "Feed corrected after settlement", injection: "Ticket tries to instruct the model",
  non_english: "Ticket not in English", vague_match_name: "Match named vaguely",
};

export function Gates({ s }: { s: Snapshot }) {
  return (
    <div className={styles.wrap}>
      <div>
        <h3 className={styles.h3}>Release gate for model, prompt and sampling changes</h3>
        <table className={styles.table}>
          <thead>
            <tr><th scope="col">Change</th><th scope="col">Verdict</th><th scope="col" className="num">Wrong on fresh weeks</th><th scope="col" className="num">Left for a person</th></tr>
          </thead>
          <tbody>
            {s.release_gates.map((g) => (
              <tr key={g.id}>
                <th scope="row">{g.title}{g.reasons.length ? <span className={styles.why}>{g.reasons.join("; ")}</span> : null}</th>
                <td className={g.verdict === "block" ? styles.block : styles.ship}>{g.verdict === "block" ? "Blocked" : "Ships"}</td>
                <td className="num">{g.fresh.wrong_before} → {g.fresh.wrong_after}</td>
                <td className="num">{pct(g.fresh.open_before)} → {pct(g.fresh.open_after)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className={styles.note}>Verdicts use labelled history only; the arrows are measured afterwards on two fresh weeks. Right call in {s.release_gate_accuracy.correct} of {s.release_gate_accuracy.total} across held-out seeds.</p>
      </div>
      <div>
        <h3 className={styles.h3}>Regression suite, production model</h3>
        <table className={styles.table}>
          <thead><tr><th scope="col">Case type</th><th scope="col" className="num">Cases</th><th scope="col" className="num">Right</th><th scope="col" className="num">To a person</th><th scope="col" className="num">Wrong</th></tr></thead>
          <tbody>
            {Object.entries(s.suite.production).map(([k, v]) => (
              <tr key={k}><th scope="row">{TAG[k] ?? k}</th><td className="num">{v.cases}</td><td className="num">{v.pass}</td><td className="num">{v.open}</td><td className="num">{v.wrong}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
