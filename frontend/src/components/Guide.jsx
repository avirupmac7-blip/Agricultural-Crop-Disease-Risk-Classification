import { useEffect, useRef, useState } from "react";
import { getGuide } from "../api.js";
import { pick } from "../i18n.js";

export default function Guide({ lang, t, focus }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [crop, setCrop] = useState(focus?.crop || "");
  const focusRef = useRef();

  useEffect(() => { getGuide().then((g) => { setData(g); setCrop((c) => c || Object.keys(g.crops)[0]); }).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { if (focus?.crop) setCrop(focus.crop); }, [focus]);
  useEffect(() => { focusRef.current?.scrollIntoView({ block: "center" }); }, [crop, data]);

  if (err) return <p className="note bad">{err}</p>;
  if (!data) return null;
  const names = Object.keys(data.crops).sort((a, b) => pick(data.crops[a].name, lang).localeCompare(pick(data.crops[b].name, lang)));
  const c = data.crops[crop];
  const stages = (list) => list.map((s) => t.stages[s] || s).join(", ");

  return (
    <section className="guide">
      <h1>{t.guideTitle}</h1>
      <p className="lede">{t.guideSub}</p>
      <label className="field guide-pick">{t.crop}
        <select value={crop} onChange={(e) => setCrop(e.target.value)}>
          {names.map((k) => <option key={k} value={k}>{pick(data.crops[k].name, lang)}</option>)}
        </select>
      </label>
      {c && (
        <>
          <div className="guide-list">
            {Object.keys(c.diseases).length === 0 && <p className="muted">{t.noDiseases}</p>}
            {Object.entries(c.diseases).map(([k, d]) => (
              <article key={k} className={`guide-card ${focus?.disease === k && focus?.crop === crop ? "focus" : ""}`}
                ref={focus?.disease === k && focus?.crop === crop ? focusRef : null}>
                <h2>{pick(d.name, lang)}</h2>
                <p>{pick(d.advice, lang)}</p>
                {d.guide && (
                  <details className="sourced">
                    <summary>{t.sourcedDetail}</summary>
                    {d.guide.symptoms && <p><b>{t.symptoms}:</b> {d.guide.symptoms}</p>}
                    {d.guide.conditions && <p><b>{t.conditions}:</b> {d.guide.conditions}</p>}
                    <p><b>{t.management}:</b></p>
                    <ul>{d.guide.management.map((m, i) => <li key={i}>{m}</li>)}</ul>
                    <p className="fineprint">{t.sourceLabel}: <a href={d.guide.url} target="_blank" rel="noreferrer noopener">{d.guide.source}</a>. {t.riskBasis}: {d.guide.risk_basis}</p>
                    <p className="fineprint">{t.englishOnly}</p>
                  </details>
                )}
                <p className="meta">
                  <span>{t.baseRisk}: <b>{Math.round(d.base_risk * 100)}/100</b></span>
                  {d.peak_stages.length > 0 && <span>{t.peak}: <b>{stages(d.peak_stages)}</b></span>}
                </p>
              </article>
            ))}
          </div>
          <div className="guide-sources">
            <h3>{t.sources}</h3>
            <ul>
              {[...(c.sources || []), ...data.general_sources].map((s) => (
                <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer noopener">{s.title}</a></li>
              ))}
            </ul>
            <p className="fineprint">{t.officer}</p>
          </div>
        </>
      )}
    </section>
  );
}
