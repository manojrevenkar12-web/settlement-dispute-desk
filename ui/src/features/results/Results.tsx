import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { EmptyState } from "../../components/States";
import { eur, n1, pct } from "../../lib/format";
import type { Design } from "../../lib/types";
import styles from "./Results.module.css";

export const LABEL: Record<string, string> = {
  status_quo: "Support desk works every ticket",
  merge_only: "Merge duplicates first, no AI",
  llm_agent: "One LLM agent answers each ticket",
  platform: "This desk",
  no_merge: "without merging duplicates",
  no_verifier: "without the evidence checks",
  llm_settles: "with the model settling instead of code",
  no_guardrails: "without reply checks",
  no_monitoring: "without drift monitoring",
};
const MAIN = ["status_quo", "merge_only", "llm_agent", "platform"];

export function Results({ designs, weeks }: { designs: Design[]; weeks: [number, number] }) {
  const [open, setOpen] = useState(false);
  if (designs.length === 0) return <EmptyState title="No results yet">Run the held-out lab, then write the snapshot.</EmptyState>;
  const row = (d: Design, ab = false) => (
    <motion.tr key={d.design} className={d.design === "platform" ? styles.ours : ab ? styles.ab : undefined}
      initial={ab ? { opacity: 0 } : false} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.16 }}>
      <th scope="row">{ab ? `Desk ${LABEL[d.design]}` : LABEL[d.design]}</th>
      <td className="num">{n1(d.wrong_per_1k)}</td>
      <td className="num">{pct(d.auto_rate)}</td>
      <td className="num">{n1(d.support_minutes)}</td>
      <td className="num">{d.median_hours < 0.1 ? "minutes" : `${n1(d.median_hours)} h`}</td>
      <td className="num">{pct(d.open_errors_routed)}</td>
      <td className="num">{eur(d.cost_eur)}</td>
    </motion.tr>
  );
  return (
    <div className={styles.wrap}>
      <table className={styles.table}>
        <caption className={styles.caption}>Held-out seeds, weeks {weeks[0]} to {weeks[1]}. Per operator ticket.</caption>
        <thead>
          <tr>
            <th scope="col">How tickets are handled</th>
            <th scope="col" className="num">Wrong answers / 1,000</th>
            <th scope="col" className="num">Answered without review</th>
            <th scope="col" className="num">Support minutes</th>
            <th scope="col" className="num">Median time to answer</th>
            <th scope="col" className="num">Feed errors sent to data team</th>
            <th scope="col" className="num">Cost</th>
          </tr>
        </thead>
        <tbody>
          {designs.filter((d) => MAIN.includes(d.design)).map((d) => row(d))}
          <AnimatePresence>{open ? designs.filter((d) => !MAIN.includes(d.design)).map((d) => row(d, true)) : null}</AnimatePresence>
        </tbody>
      </table>
      <button type="button" className={styles.toggle} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {open ? "Hide the ablations" : "Show the ablations: what each part of the desk is worth"}
      </button>
      <p className={styles.note}>A wrong answer tells an operator the wrong outcome (win, lose or void) against the official record. Cost counts people at €55 an hour plus model calls.</p>
      {open ? (
        <p className={styles.note}>Without merging, every duplicate ticket counts as its own QA label, so one feed error with many tickets is counted many times. That ablation answers more alone, but its confidence bound is not valid.</p>
      ) : null}
    </div>
  );
}
