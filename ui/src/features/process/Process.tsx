import { CATEGORY, pct } from "../../lib/format";
import type { Snapshot } from "../../lib/types";
import styles from "./Process.module.css";

/** The engagement in four steps: what the work was, what got simplified, where AI helps, where it does not. */
export function Process({ s }: { s: Snapshot }) {
  const e = s.engagement;
  const steps = [
    { title: "How the work was done", body: `About ${e.tickets_per_week} operator tickets a week, each read, matched to a fixture, checked against feed history and the match report, and answered by hand. One feed problem brings ${e.tickets_per_incident} tickets on average and up to ${e.largest_incident}.` },
    { title: "Simplify before automating", body: "Code reads the fixture, market and selection out of each ticket and merges duplicates into one incident. No model is involved, and it alone takes most of the queue's waiting time away." },
    { title: "Where AI helps", body: "Reading free-text official match reports, quoting the exact line for each stat, reading tickets the parser cannot, and drafting replies in the operator's language." },
    { title: "Where it does not", body: "Settling the market, deciding whether the feed was corrected, and anything a rule decides. Code applies the rulebook; a person sees every case the evidence cannot settle." },
  ];
  return (
    <div className={styles.wrap}>
      <ol className={styles.steps}>
        {steps.map((x) => (
          <li key={x.title}>
            <h3>{x.title}</h3>
            <p>{x.body}</p>
          </li>
        ))}
      </ol>
      <table className={styles.table}>
        <caption className={styles.caption}>Share of incidents answered without review once live, by what the evidence showed</caption>
        <tbody>
          {Object.entries(e.auto_by_category).map(([k, v]) => (
            <tr key={k}>
              <th scope="row">{CATEGORY[k] ?? k}</th>
              <td className="num">{pct(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
