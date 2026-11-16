import { useEffect, useRef, useState } from "react";
import { predict } from "../api.js";
import { pick, SPEECH } from "../i18n.js";

export default function Scan({ meta, lang, t, onResult }) {
  const crops = Object.keys(meta.crops);
  const [crop, setCrop] = useState(crops[0]);
  const [stage, setStage] = useState("vegetative");
  const [field, setField] = useState("");
  const [coords, setCoords] = useState(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [res, setRes] = useState(null);
  const [speaking, setSpeaking] = useState(false);
  const inputRef = useRef();

  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  useEffect(() => { window.speechSynthesis?.cancel(); setSpeaking(false); }, [lang]);

  const choose = (f) => {
    if (!f) return;
    setFile(f); setRes(null); setErr("");
    setPreview(URL.createObjectURL(f));
  };
  const locate = () => navigator.geolocation?.getCurrentPosition(
    (p) => setCoords({ lat: p.coords.latitude, lon: p.coords.longitude }), () => setErr("Location permission denied"));

  const submit = async () => {
    if (!file) return;
    setBusy(true); setErr("");
    const fd = new FormData();
    fd.append("file", file); fd.append("crop", crop); fd.append("stage", stage); fd.append("field", field); fd.append("lang", lang);
    if (coords) { fd.append("lat", coords.lat); fd.append("lon", coords.lon); }
    try { const r = await predict(fd); setRes(r); onResult?.(r); }
    catch (e) { setErr(e.message); setRes(null); }
    setBusy(false);
  };

  const speak = () => {
    const synth = window.speechSynthesis;
    if (!synth) return setErr("Voice output is not supported in this browser");
    if (speaking) { synth.cancel(); return setSpeaking(false); }
    const lvl = t[res.risk.level];
    const text = `${pick(meta.crops[res.crop].name, lang)}. ${pick(res.disease_name, lang)}. ${t.risk}: ${lvl}. ${pick(res.advice, lang)}`;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = SPEECH[lang];
    const v = synth.getVoices().find((x) => x.lang.toLowerCase().startsWith(lang));
    if (v) u.voice = v;
    u.onend = () => setSpeaking(false);
    setSpeaking(true); synth.speak(u);
  };

  return (
    <section>
      <div className="card form">
        <label>{t.crop}
          <select value={crop} onChange={(e) => setCrop(e.target.value)}>
            {crops.map((c) => <option key={c} value={c}>{pick(meta.crops[c].name, lang)}</option>)}
          </select></label>
        <label>{t.stage}
          <select value={stage} onChange={(e) => setStage(e.target.value)}>
            {meta.stages.map((s) => <option key={s} value={s}>{t.stages[s]}</option>)}
          </select></label>
        <label>{t.field}<input value={field} onChange={(e) => setField(e.target.value)} placeholder="North plot" /></label>
        <button type="button" className="ghost" onClick={locate}>{coords ? `✓ ${t.located}` : `📍 ${t.location}`}</button>
        <input ref={inputRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => choose(e.target.files[0])} />
        <button type="button" className="drop" onClick={() => inputRef.current.click()}>
          {preview ? <img src={preview} alt="leaf preview" /> : <span>📷 {t.upload}</span>}
        </button>
        <button className="primary" disabled={!file || busy} onClick={submit}>{busy ? t.analysing : t.analyse}</button>
        {err && <div className="banner bad">{err}</div>}
      </div>

      {res && (
        <div className="card result">
          {res.demo_mode && <div className="banner warn">{t.demo}</div>}
          {res.low_confidence && <div className="banner warn">{t.lowconf}</div>}
          <div className="head">
            <div>
              <h2>{pick(res.disease_name, lang)}</h2>
              <p className="muted">{pick(meta.crops[res.crop].name, lang)} · {t.confidence} {Math.round(res.confidence * 100)}%</p>
            </div>
            <span className={`badge ${res.risk.level}`}>{t.risk}: {t[res.risk.level]} ({Math.round(res.risk.score * 100)})</span>
          </div>
          <div className="meter"><div style={{ width: `${Math.min(100, res.severity.fraction * 100 * 2)}%` }} /></div>
          <p className="muted">{t.severity}: {t[res.severity.label]} ({(res.severity.fraction * 100).toFixed(1)}% )</p>
          <div className="pair">
            <figure><img src={preview} alt={t.original} /><figcaption>{t.original}</figcaption></figure>
            <figure><img src={`data:image/png;base64,${res.heatmap_png_b64}`} alt={t.heatmap} /><figcaption>{t.heatmap}</figcaption></figure>
          </div>
          <h3>{t.advice}</h3>
          <p>{pick(res.advice, lang)}</p>
          <button className="ghost" onClick={speak}>{speaking ? `⏹ ${t.stop}` : `🔊 ${t.listen}`}</button>
          <h4>{t.other}</h4>
          <ul className="top3">{res.top3.map((x) => <li key={x.disease}>{pick(x.name, lang)} <b>{Math.round(x.prob * 100)}%</b></li>)}</ul>
        </div>
      )}
    </section>
  );
}
