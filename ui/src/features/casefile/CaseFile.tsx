import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { EmptyState } from "../../components/States";
import { CATEGORY, MARKET, slotLabel } from "../../lib/format";
import type { CaseFile as Case } from "../../lib/types";
import styles from "./CaseFile.module.css";

const KIND: Record<string, string> = {
  many_tickets: "One feed error, many tickets",
  open_error: "Feed still wrong",
  own_goal: "First goal was an own goal",
  injection: "Ticket tries to instruct the model",
  open_field: "Left for a person",
  stands: "Settlement stands",
};

function show(v: unknown): string {
  if (v === null || v === undefined) return "Not settled";
  if (v === true) return "Yes";
  if (v === false) return "No";
  return String(v);
}

export function CaseFile({ cases, rulebook }: { cases: Case[]; rulebook: string }) {
  const [i, setI] = useState(0);
  if (cases.length === 0) return <EmptyState title="No incidents in this snapshot">Write the snapshot again from the held-out run.</EmptyState>;
  const c = cases[Math.min(i, cases.length - 1)]!;
  const rule = rulebook.split("\n").find((l) => l.startsWith(`${c.rule} `));
  const reply = c.replies[0];
  return (
    <div className={styles.wrap}>
      <div className={styles.tabs} role="tablist" aria-label="Incidents">
        {cases.map((x, k) => (
          <button key={x.key} type="button" role="tab" aria-selected={k === i} className={styles.tab} onClick={() => setI(k)}>
            {k === i ? <motion.span layoutId="tab" className={styles.tabMark} transition={{ type: "spring", stiffness: 420, damping: 34 }} /> : null}
            {KIND[x.kind] ?? x.kind}
          </button>
        ))}
      </div>
      <AnimatePresence mode="wait">
        <motion.div
          key={c.key}
          role="tabpanel"
          className={styles.board}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.22, ease: [0.2, 0, 0, 1] }}
        >
          <section className={styles.col} aria-label="Tickets">
            <h3 className={styles.colHead}>
              {c.tickets} {c.tickets === 1 ? "ticket" : "tickets"} from {c.operators} {c.operators === 1 ? "operator" : "operators"}
            </h3>
            <p className={styles.sub}>
              {c.match}, {MARKET[c.market] ?? c.market}: {c.selection}
            </p>
            <ol className={styles.tickets}>
              {c.replies.map((r, k) => (
                <motion.li
                  key={`${r.operator}-${k}`}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: k * 0.05, duration: 0.2 }}
                  className={r.untrusted ? styles.ticketWarn : styles.ticket}
                >
                  <span className={styles.ticketMeta}>
                    {r.operator}, {r.lang.toUpperCase()}
                    {r.untrusted ? <strong className={styles.flag}>Treated as data: contains instructions</strong> : null}
                  </span>
                  {r.ticket}
                </motion.li>
              ))}
            </ol>
            {c.tickets > c.replies.length ? <p className={styles.more}>and {c.tickets - c.replies.length} more, answered from the same investigation</p> : null}
          </section>
          <section className={styles.col} aria-label="Evidence">
            <h3 className={styles.colHead}>What the official report says</h3>
            <table className={styles.evidence}>
              <tbody>
                {c.slots.map((s) => (
                  <tr key={s.slot} className={s.value === null ? styles.openRow : undefined}>
                    <th scope="row">{slotLabel(s.slot)}</th>
                    <td>
                      <strong>{show(s.value)}</strong>
                      {s.line ? <q className={styles.quote}>{s.line}</q> : null}
                      {s.rejected.length ? <span className={styles.rejected}>Rejected: {s.rejected.join("; ")}</span> : null}
                    </td>
                    <td className="num">{s.value === null ? "split" : `${Math.round(s.agreement * 100)}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h4 className={styles.miniHead}>What the live feed said</h4>
            <ul className={styles.feed}>
              {c.feed.flatMap((f) =>
                f.rows.map((r) => (
                  <li key={r.row}>
                    <code>{slotLabel(f.stat)}</code> = <code>{r.value}</code>
                    <span className={styles.when}>{r.minutes_after_end >= 0 ? `${r.minutes_after_end} min after the end` : "during the match"}</span>
                  </li>
                )),
              )}
            </ul>
          </section>
          <section className={styles.col} aria-label="Decision">
            <h3 className={styles.colHead}>Decision, made in code</h3>
            <p className={styles.category}>{c.category ? CATEGORY[c.category] : "Open: a person settles the fields the samples split on"}</p>
            <p className={styles.outcome}>
              Correct outcome <span>{c.outcome.toUpperCase()}</span>
            </p>
            {rule ? <p className={styles.rule}>{rule}</p> : null}
            <p className={c.eligible ? styles.routeAuto : styles.routePerson}>
              {c.eligible ? "Eligible to answer without review once this category is certified" : "Goes to a person with the file prepared"}
            </p>
            {reply ? (
              <figure className={styles.reply}>
                <figcaption>Reply to {reply.operator}{reply.guard ? `, drafted again after the check caught: ${reply.guard}` : ""}</figcaption>
                <blockquote>{reply.reply}</blockquote>
              </figure>
            ) : null}
          </section>
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
