import { useEffect, useState } from "react";
import { getHistory } from "../api.js";
import { pick } from "../i18n.js";

function Trend({ scans }) {
  const pts = [...scans].reverse();
  if (pts.length < 2) return null;
  const W = 600, H = 160, p = 24;
  const x = (i) => p + (i * (W - 2 * p)) / (pts.length - 1);
  const y = (v) => H - p - v * (H - 2 * p);
  const d = pts.map((s, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(s.risk_score).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="trend" role="img" aria-label="risk trend">
      {[0.35, 0.65].map((v) => <line key={v} x1={p} x2={W - p} y1={y(v)} y2={y(v)} className="grid" />)}
      <path d={d} fill="none" strokeWidth="2.5" className="line" />
      {pts.map((s, i) => <circle key={s.id} cx={x(i)} cy={y(s.risk_score)} r="4" className={`dot ${s.risk_level}`} />)}
    </svg>
  );
}

export default function History({ meta, lang, t }) {
  const [field, setField] = useState("");
  const [data, setData] = useState({ scans: [], fields: [] });
  useEffect(() => { getHistory(field).then(setData).catch(() => {}); }, [field]);
  const name = (s) => meta ? pick(meta.crops[s.crop]?.diseases[s.disease]?.name, lang) || s.disease : s.disease;

  return (
    <section>
      <div className="card">
        <select value={field} onChange={(e) => setField(e.target.value)}>
          <option value="">{t.allFields}</option>
          {data.fields.map((f) => <option key={f}>{f}</option>)}
        </select>
        {data.scans.length === 0 ? <p className="muted">{t.noHistory}</p> : (
          <>
            <h3>{t.trend}</h3>
            <Trend scans={data.scans} />
            <table>
              <tbody>
                {data.scans.map((s) => (
                  <tr key={s.id}>
                    <td>{new Date(s.ts * 1000).toLocaleDateString()}</td>
                    <td>{s.field || "-"}</td>
                    <td>{pick(meta?.crops[s.crop]?.name, lang) || s.crop}</td>
                    <td>{name(s)}</td>
                    <td><span className={`badge ${s.risk_level}`}>{t[s.risk_level]}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </div>
    </section>
  );
}
