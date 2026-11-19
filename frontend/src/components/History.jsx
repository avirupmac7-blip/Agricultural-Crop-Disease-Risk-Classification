import { useEffect, useState } from "react";
import { getHistory } from "../api.js";
import { pick, gradeOf } from "../i18n.js";

function Trend({ scans }) {
  const pts = [...scans].reverse();
  if (pts.length < 2) return null;
  const W = 720, H = 220, px = 14, top = 12, bot = 12;
  const x = (i) => px + (i * (W - 2 * px)) / (pts.length - 1);
  const y = (v) => H - bot - v * (H - top - bot);
  const line = pts.map((s, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(s.risk_score).toFixed(1)}`).join(" ");
  const area = `${line} L${x(pts.length - 1)},${H - bot} L${x(0)},${H - bot} Z`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="trend" role="img" aria-label="Risk score of each scan over time">
      <defs><linearGradient id="fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#1F5B34" stopOpacity=".28" /><stop offset="1" stopColor="#1F5B34" stopOpacity="0" /></linearGradient></defs>
      <rect x="0" width={W} y={y(1)} height={y(0.65) - y(1)} className="band high" />
      <rect x="0" width={W} y={y(0.65)} height={y(0.35) - y(0.65)} className="band medium" />
      <rect x="0" width={W} y={y(0.35)} height={y(0) - y(0.35)} className="band low" />
      <path d={area} fill="url(#fill)" />
      <path d={line} className="line" />
      {pts.map((s, i) => <circle key={s.id} cx={x(i)} cy={y(s.risk_score)} r="5" className={`dot ${s.risk_level}`} />)}
    </svg>
  );
}

export default function History({ meta, lang, t }) {
  const [field, setField] = useState("");
  const [data, setData] = useState({ scans: [], fields: [] });
  useEffect(() => { getHistory(field).then(setData).catch(() => {}); }, [field]);
  const dname = (s) => pick(meta?.crops[s.crop]?.diseases[s.disease]?.name, lang) || s.disease;
  const cname = (s) => pick(meta?.crops[s.crop]?.name, lang) || s.crop;

  const sick = data.scans.filter((s) => s.disease !== "healthy");
  const counts = sick.reduce((m, s) => ({ ...m, [`${s.crop}|${s.disease}`]: (m[`${s.crop}|${s.disease}`] || 0) + 1 }), {});
  const topKey = Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
  const top = topKey && sick.find((s) => `${s.crop}|${s.disease}` === topKey);

  return (
    <section className="page">
      <div className="page-head">
        <h1>{t.history}</h1>
        <select value={field} onChange={(e) => setField(e.target.value)} aria-label={t.field}>
          <option value="">{t.allFields}</option>
          {data.fields.map((f) => <option key={f}>{f}</option>)}
        </select>
      </div>
      {data.scans.length === 0 ? <p className="empty">{t.noHistory}</p> : (
        <>
          <dl className="stats">
            <div><dt>{t.scans}</dt><dd>{data.scans.length}</dd></div>
            <div><dt>{t.highRisk}</dt><dd className="hot">{data.scans.filter((s) => s.risk_level === "high").length}</dd></div>
            <div><dt>{t.commonest}</dt><dd className="word">{top ? dname(top) : "-"}</dd></div>
          </dl>
          <h2>{t.trend}</h2>
          <Trend scans={data.scans} />
          <ul className="log">
            {data.scans.map((s) => (
              <li key={s.id}>
                <time>{new Date(s.ts * 1000).toLocaleDateString(lang === "en" ? "en-IN" : `${lang}-IN`, { day: "numeric", month: "short" })}</time>
                <span className="log-main"><b>{dname(s)}</b><small>{cname(s)}{s.field ? `, ${s.field}` : ""}</small></span>
                <span className="pills">
                  <span className={`pill ${s.risk_level}`}>{t.risk} {Math.round(s.risk_score * 100)}</span>
                  <span className={`pill grade-${gradeOf(100 - Math.round(s.risk_score * 100))}`}>{t[gradeOf(100 - Math.round(s.risk_score * 100))]}</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
