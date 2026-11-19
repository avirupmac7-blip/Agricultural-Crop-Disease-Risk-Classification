import { pick } from "../i18n.js";

// Weather and soil notes from the backend arrive as {code, params, source}; the wording lives in i18n.
export default function FieldConditions({ res, meta, lang, t }) {
  const c = res.conditions;
  if (!c) return null;
  const cropName = pick(meta.crops[res.crop].name, lang);
  const diseaseName = pick(res.disease_name, lang);
  const soilWord = (k) => t[k] || k;
  const fill = (n) => {
    const p = { ...n.params, disease: diseaseName, crop: cropName };
    if (p.type) p.type = soilWord(p.type);
    if (p.best) p.best = p.best.map(soilWord).join(", ");
    return (t.notes[n.code] || n.code).replace(/\{(\w+)\}/g, (_, k) => (p[k] ?? ""));
  };
  const notes = [...c.weather_notes, ...c.soil_notes];
  const noWeather = c.weather_requested && !c.weather;
  if (!notes.length && !noWeather) return null;
  return (
    <section className="conditions" aria-label={t.fcTitle}>
      <h3>{t.fcTitle}</h3>
      {noWeather && <p className="muted">{t.wxNoData}</p>}
      <ul>
        {notes.map((n, i) => (
          <li key={i}>
            {fill(n)}
            {n.source && <> <a href={n.source.url} target="_blank" rel="noreferrer noopener">{t.noteSource}: {n.source.title}</a></>}
          </li>
        ))}
      </ul>
    </section>
  );
}
