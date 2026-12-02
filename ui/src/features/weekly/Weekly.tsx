import type { WeekRow } from "../../lib/types";
import styles from "./Weekly.module.css";

const W = 440;
const H = 180;
const P = { l: 40, r: 14, t: 14, b: 26 };

function Chart({ title, label, rows, series, max, fmt, drift }: {
  title: string; label: string; rows: WeekRow[]; series: { key: string; name: string; muted?: boolean; dashed?: boolean; pick: (r: WeekRow) => number }[];
  max: number; fmt: (x: number) => string; drift: number;
}) {
  const x = (i: number) => P.l + (i / Math.max(rows.length - 1, 1)) * (W - P.l - P.r);
  const y = (v: number) => H - P.b - (Math.min(v, max) / max) * (H - P.t - P.b);
  const di = rows.findIndex((r) => r.week === drift);
  return (
    <figure className={styles.fig}>
      <figcaption>{title}</figcaption>
      <ul className={styles.legend} aria-hidden="true">
        {series.map((s) => (
          <li key={s.key}>
            <svg width="22" height="8"><line x1="0" x2="22" y1="4" y2="4" className={s.muted ? styles.muted : s.dashed ? styles.dashed : styles.line} /></svg>
            {s.name}
          </li>
        ))}
      </ul>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
        {[0, max / 2, max].map((t) => (
          <g key={t}>
            <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className={styles.grid} />
            <text x={P.l - 6} y={y(t) + 4} textAnchor="end" className={styles.tick}>{fmt(t)}</text>
          </g>
        ))}
        {rows.map((r, i) => <text key={r.week} x={x(i)} y={H - 8} textAnchor="middle" className={styles.tick}>{r.week}</text>)}
        {di >= 0 ? (
          <g>
            <line x1={x(di)} x2={x(di)} y1={P.t} y2={H - P.b} className={styles.drift} />
            <text x={x(di) + 4} y={P.t + 10} className={styles.driftLabel}>model update</text>
          </g>
        ) : null}
        {series.map((s) => (
          <g key={s.key}>
            <polyline points={rows.map((r, i) => `${x(i)},${y(s.pick(r))}`).join(" ")} className={s.muted ? styles.muted : s.dashed ? styles.dashed : styles.line} />
          </g>
        ))}
      </svg>
    </figure>
  );
}

export function Weekly({ rows, drift }: { rows: WeekRow[]; drift: number }) {
  const maxWrong = Math.ceil(Math.max(...rows.map((r) => Math.max(r.status_quo?.wrong_per_1k ?? 0, r.no_monitoring?.wrong_per_1k ?? 0))) / 20) * 20 || 20;
  const maxH = Math.ceil(Math.max(...rows.map((r) => r.status_quo?.median_hours ?? 0)) / 5) * 5 || 5;
  return (
    <div className={styles.wrap}>
      <Chart title="Wrong answers per 1,000 tickets, by week" label="Wrong answers per week for the status quo, the desk and the desk without monitoring" rows={rows} max={maxWrong} fmt={(v) => v.toFixed(0)} drift={drift}
        series={[
          { key: "sq", name: "Status quo", muted: true, pick: (r) => r.status_quo?.wrong_per_1k ?? 0 },
          { key: "nm", name: "Desk without monitoring", dashed: true, pick: (r) => r.no_monitoring?.wrong_per_1k ?? 0 },
          { key: "pl", name: "Desk", pick: (r) => r.platform?.wrong_per_1k ?? 0 },
        ]} />
      <Chart title="Median hours until an operator gets an answer" label="Median hours to answer for the status quo and the desk" rows={rows} max={maxH} fmt={(v) => v.toFixed(0)} drift={drift}
        series={[
          { key: "sq", name: "Status quo", muted: true, pick: (r) => r.status_quo?.median_hours ?? 0 },
          { key: "pl", name: "Desk", pick: (r) => r.platform?.median_hours ?? 0 },
        ]} />
    </div>
  );
}
