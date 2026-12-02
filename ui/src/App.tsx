import { motion } from "framer-motion";
import { ErrorState, Section, Skeleton } from "./components/States";
import { CaseFile } from "./features/casefile/CaseFile";
import { Gates } from "./features/gates/Gates";
import { Process } from "./features/process/Process";
import { Results } from "./features/results/Results";
import { Weekly } from "./features/weekly/Weekly";
import { useSnapshot } from "./lib/useSnapshot";
import styles from "./App.module.css";

export function App() {
  const load = useSnapshot();
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: [0.2, 0, 0, 1] }}>
          <p className={styles.kicker}>settlement-dispute-desk</p>
          <h1 className={styles.h1}>One feed error, dozens of tickets, one checked answer</h1>
          <p className={styles.lede}>
            When the live feed gets a stat wrong, every operator who settled on it writes in. The desk merges their tickets, reads the official match report with quoted evidence, settles in code by the rulebook, and answers each operator in their own words.
          </p>
        </motion.div>
        {load.state === "ready" ? <p className={styles.meta}>Simulated season, held-out seeds {load.data.seeds.join(", ")}, run once. Config {load.data.config_hash}.</p> : null}
      </header>
      <main>
        {load.state === "loading" ? (
          <><Skeleton lines={2} /><Skeleton tall /><Skeleton lines={5} /></>
        ) : load.state === "error" ? (
          <ErrorState message={load.message} onRetry={load.retry} />
        ) : (
          <>
            <Section id="incident" title="Inside one incident">
              <CaseFile cases={load.data.cases} rulebook={load.data.rulebook} />
            </Section>
            <Section id="results" title="A season of disputes, handled five ways" lede="The same simulated weeks, tickets and model samples for every design.">
              <Results designs={load.data.designs} weeks={load.data.weeks_live} />
            </Section>
            <Section id="weeks" title="Week by week, including a silent model update" lede={`In week ${load.data.drift.week} the provider changes the production model. Monitoring watches for samples that disagree and evidence that fails its check, and rolls back when they rise.`}>
              <Weekly rows={load.data.weekly} drift={load.data.drift.week} />
            </Section>
            <Section id="process" title="The engagement: simplify first, then automate">
              <Process s={load.data} />
            </Section>
            <Section id="gates" title="Every change is tested before release">
              <Gates s={load.data} />
            </Section>
          </>
        )}
      </main>
      <footer className={styles.footer}><p>Every number here comes from a simulation with its own ground truth. The README says what is simulated and what is not.</p></footer>
    </div>
  );
}
