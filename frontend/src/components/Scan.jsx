import { useEffect, useRef, useState } from "react";
import { predict } from "../api.js";
import { pick, SPEECH } from "../i18n.js";
import { CropIcon, Icon } from "./Icons.jsx";
import FieldConditions from "./FieldConditions.jsx";
import HealthGrade from "./HealthGrade.jsx";
import Gauge from "./Gauge.jsx";

function Compare({ before, after, t }) {
  const [pos, setPos] = useState(50);
  return (
    <figure className="compare">
      <div className="compare-stage">
        <img src={after} alt={t.heatmap} />
        <img src={before} alt={t.original} className="compare-top" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }} />
        <span className="compare-line" style={{ left: `${pos}%` }} aria-hidden="true" />
        <input type="range" min="0" max="100" value={pos} onChange={(e) => setPos(+e.target.value)} aria-label={t.compare} />
        <span className="tag left">{t.original}</span><span className="tag right">{t.heatmap}</span>
      </div>
      <figcaption>{t.compare}</figcaption>
    </figure>
  );
}

const AFF = {
  en: { title: "Affected areas", sub: "Diseased patches outlined and coloured by how badly they are affected.", severe: "Severe", moderate: "Moderate", mild: "Mild", healthy: "Healthy (left as is)", most: "Most affected area", total: "Leaf affected", patches: "Patches found", ofLeaf: "of leaf", none: "No diseased patches found on this leaf." },
  hi: { title: "प्रभावित हिस्से", sub: "रोगग्रस्त हिस्सों को घेरा गया है और नुकसान के हिसाब से रंगा गया है।", severe: "गंभीर", moderate: "मध्यम", mild: "हल्का", healthy: "स्वस्थ (वैसा ही)", most: "सबसे अधिक प्रभावित हिस्सा", total: "पत्ती प्रभावित", patches: "मिले धब्बे", ofLeaf: "पत्ती का", none: "इस पत्ती पर कोई रोगग्रस्त धब्बा नहीं मिला।" },
  kn: { title: "ಬಾಧಿತ ಭಾಗಗಳು", sub: "ರೋಗಗ್ರಸ್ತ ಭಾಗಗಳನ್ನು ಗುರುತಿಸಿ, ಹಾನಿಯ ಪ್ರಮಾಣಕ್ಕೆ ತಕ್ಕಂತೆ ಬಣ್ಣ ನೀಡಲಾಗಿದೆ.", severe: "ತೀವ್ರ", moderate: "ಮಧ್ಯಮ", mild: "ಸೌಮ್ಯ", healthy: "ಆರೋಗ್ಯಕರ (ಬದಲಾಯಿಸಿಲ್ಲ)", most: "ಅತಿ ಹೆಚ್ಚು ಬಾಧಿತ ಭಾಗ", total: "ಎಲೆ ಬಾಧಿತ", patches: "ಕಂಡ ಕಲೆಗಳು", ofLeaf: "ಎಲೆಯ", none: "ಈ ಎಲೆಯಲ್ಲಿ ರೋಗಗ್ರಸ್ತ ಕಲೆಗಳು ಕಂಡುಬಂದಿಲ್ಲ." },
  bn: { title: "আক্রান্ত অংশ", sub: "রোগাক্রান্ত অংশগুলি চিহ্নিত ও ক্ষতির মাত্রা অনুযায়ী রং করা হয়েছে।", severe: "গুরুতর", moderate: "মাঝারি", mild: "হালকা", healthy: "সুস্থ (অপরিবর্তিত)", most: "সবচেয়ে বেশি আক্রান্ত অংশ", total: "পাতা আক্রান্ত", patches: "দাগ পাওয়া গেছে", ofLeaf: "পাতার", none: "এই পাতায় কোনো রোগাক্রান্ত দাগ পাওয়া যায়নি।" },
};

function AffectedAreas({ data, lang }) {
  if (!data) return null;
  const a = AFF[lang] || AFF.en;
  const rows = [["severe", "#D7301F"], ["moderate", "#F28C28"], ["mild", "#F5D033"]];
  return (
    <section className="affected">
      <div className="affected-img">
        <img src={`data:image/png;base64,${data.png_b64}`} alt={a.title} />
      </div>
      <div className="affected-info">
        <h3>{a.title}</h3>
        <p className="muted">{a.sub}</p>
        {data.patches === 0 ? <p>{a.none}</p> : (<>
          <div className="aff-stats">
            <div><span>{a.total}</span><b>{data.total}%</b></div>
            <div><span>{a.patches}</span><b>{data.patches}</b></div>
          </div>
          <ul className="aff-legend">
            {rows.map(([k, c]) => (
              <li key={k}><i style={{ background: c }} /><span>{a[k]}</span><b>{data.by_level[k]}% {a.ofLeaf}</b></li>
            ))}
            <li><i style={{ background: "#3E8A2A" }} /><span>{a.healthy}</span></li>
            {data.most && <li><i className="box" /><span>{a.most}</span><b>{a[data.most.level]}, {data.most.share}%</b></li>}
          </ul>
        </>)}
      </div>
    </section>
  );
}

export default function Scan({ meta, lang, t, onResult, onGuide }) {
  const trained = meta.mode === "trained";
  const CURATED = ["tomato", "potato", "rice", "wheat"].filter((k) => meta.crops[k]);
  const more = Object.keys(meta.crops).filter((k) => !CURATED.includes(k))
    .sort((a, b) => pick(meta.crops[a].name, lang).localeCompare(pick(meta.crops[b].name, lang)));
  const tiles = trained ? ["auto", ...CURATED] : CURATED;
  const [crop, setCrop] = useState(trained ? "auto" : CURATED[0]);
  const [stage, setStage] = useState("vegetative");
  const [field, setField] = useState("");
  const [coords, setCoords] = useState(null);
  const [soilMoisture, setSoilMoisture] = useState("");
  const [soilPh, setSoilPh] = useState("");
  const [soilType, setSoilType] = useState("");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [voiceErr, setVoiceErr] = useState("");
  const [res, setRes] = useState(null);
  const [speaking, setSpeaking] = useState(false);
  const inputRef = useRef(), camRef = useRef(), resultRef = useRef();
  const [drag, setDrag] = useState(false);

  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  useEffect(() => { window.speechSynthesis?.cancel(); setSpeaking(false); setVoiceErr(""); }, [lang]);

  // paste an image from the clipboard (Ctrl/Cmd+V), like a search-by-image box
  useEffect(() => {
    const onPaste = (e) => {
      const f = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith("image/"));
      if (f) choose(f);
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  });

  const choose = (f) => {
    if (!f) return;
    setFile(f); setRes(null); setErr("");
    setPreview(URL.createObjectURL(f));
  };
  const locate = () => navigator.geolocation?.getCurrentPosition(
    (p) => setCoords({ lat: p.coords.latitude, lon: p.coords.longitude }), () => setErr("Location permission was denied. You can still scan without it."));

  const submit = async () => {
    if (!file) return;
    setBusy(true); setErr(""); setVoiceErr("");
    const fd = new FormData();
    fd.append("file", file); if (crop !== "auto") fd.append("crop", crop); fd.append("stage", stage); fd.append("field", field); fd.append("lang", lang);
    if (coords) { fd.append("lat", coords.lat); fd.append("lon", coords.lon); }
    if (soilMoisture) fd.append("soil_moisture", soilMoisture);
    if (soilPh !== "") fd.append("soil_ph", soilPh);
    if (soilType) fd.append("soil_type", soilType);
    try {
      const r = await predict(fd); setRes(r); onResult?.(r);
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (e) { setErr(/leaf/i.test(e.message) ? t.notLeaf : e.message); setRes(null); }
    setBusy(false);
  };

  // Browsers load voices late; wait (up to 1.5s) so the first click works.
  const loadVoices = () => new Promise((resolve) => {
    const synth = window.speechSynthesis;
    const now = synth.getVoices();
    if (now.length) return resolve(now);
    const done = () => resolve(synth.getVoices());
    synth.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500);
  });

  const speak = async () => {
    const synth = window.speechSynthesis;
    if (!synth) return setVoiceErr(t.noSpeech);
    if (speaking) { synth.cancel(); return setSpeaking(false); }
    setVoiceErr("");
    const voices = await loadVoices();
    const want = SPEECH[lang].toLowerCase();
    const voice = voices.find((v) => v.lang.toLowerCase().replace("_", "-") === want)
      || voices.find((v) => v.lang.toLowerCase().startsWith(lang));
    if (!voice && lang !== "en") return setVoiceErr(t.noVoice);   // no Hindi/Kannada voice installed
    const text = `${pick(meta.crops[res.crop].name, lang)}. ${pick(res.disease_name, lang)}. ${t.risk}: ${t[res.risk.level]}, ${res.risk.score * 100 | 0}/100. ${t.health}: ${res.risk.health}/100, ${t[res.risk.grade]}. ${pick(res.advice, lang)}`;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = SPEECH[lang];
    if (voice) u.voice = voice;
    u.onend = () => setSpeaking(false);
    u.onerror = () => { setSpeaking(false); setVoiceErr(t.noVoice); };
    synth.cancel();            // clear any stuck queue (a known Chrome/Safari quirk)
    setSpeaking(true);
    synth.speak(u);
  };

  const sevPct = res ? res.severity.fraction * 100 : 0;

  return (
    <>
      <section className="scan">
        <div className="scan-copy">
          <h1>{t.headline}</h1>
          <p className="lede">{t.sub}</p>

          <fieldset className="crops">
            <legend>{t.crop}</legend>
            {tiles.map((c) => (
              <label key={c} className="crop">
                <input type="radio" name="crop" value={c} checked={crop === c} onChange={() => setCrop(c)} />
                <CropIcon crop={c} /><span>{c === "auto" ? t.auto : pick(meta.crops[c].name, lang)}</span>
              </label>
            ))}
          </fieldset>
          {more.length > 0 && (
            <label className="field more-crops">{t.moreCrops} ({more.length})
              <select value={more.includes(crop) ? crop : ""} onChange={(e) => e.target.value && setCrop(e.target.value)}>
                <option value="">{t.pickMore}</option>
                {more.map((k) => <option key={k} value={k}>{pick(meta.crops[k].name, lang)}</option>)}
              </select>
            </label>
          )}

          <fieldset className="chips">
            <legend>{t.stage}</legend>
            {meta.stages.map((s) => (
              <label key={s} className="chip">
                <input type="radio" name="stage" value={s} checked={stage === s} onChange={() => setStage(s)} /><span>{t.stages[s]}</span>
              </label>
            ))}
          </fieldset>

          <div className="row">
            <label className="field">{t.field}<input value={field} onChange={(e) => setField(e.target.value)} placeholder="North plot" /></label>
            <button type="button" className={`btn quiet ${coords ? "done" : ""}`} onClick={locate}>
              <Icon name={coords ? "check" : "pin"} size={18} />{coords ? t.located : t.location}
            </button>
          </div>

          <details className="soil-inputs">
            <summary>{t.fcTitle} <small>({t.fcOptional})</small></summary>
            <div className="row">
              <label className="field">{t.soilMoisture}
                <select value={soilMoisture} onChange={(e) => setSoilMoisture(e.target.value)}>
                  <option value="">{t.notSet}</option>
                  {["dry", "moist", "waterlogged"].map((k) => <option key={k} value={k}>{t[k]}</option>)}
                </select>
              </label>
              <label className="field">{t.soilPh}
                <input type="number" inputMode="decimal" step="0.1" min="3" max="11" value={soilPh} onChange={(e) => setSoilPh(e.target.value)} placeholder="6.5" />
              </label>
              <label className="field">{t.soilType}
                <select value={soilType} onChange={(e) => setSoilType(e.target.value)}>
                  <option value="">{t.notSet}</option>
                  {["sandy", "sandy_loam", "loam", "clay_loam", "clay"].map((k) => <option key={k} value={k}>{t[k]}</option>)}
                </select>
              </label>
            </div>
          </details>
        </div>

        <div className="scan-shot">
          <input ref={inputRef} type="file" accept="image/*" hidden onChange={(e) => choose(e.target.files[0])} />
          <input ref={camRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => choose(e.target.files[0])} />
          <button type="button" className={`finder ${preview ? "has-photo" : ""} ${busy ? "busy" : ""} ${drag ? "drag" : ""}`} onClick={() => inputRef.current.click()}
            aria-label={preview ? t.change : t.upload}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); choose(e.dataTransfer.files[0]); }}>
            <i className="c tl" /><i className="c tr" /><i className="c bl" /><i className="c br" />
            {preview ? <img src={preview} alt="" /> : <span className="finder-hint"><Icon name="camera" size={34} />{t.upload}<small>{t.dropHint}</small></span>}
            {busy && <span className="sweep" aria-hidden="true" />}
          </button>
          <div className="shot-actions">
            <button className="btn primary" disabled={!file || busy} onClick={submit}>{busy ? t.analysing : t.analyse}</button>
            <button type="button" className="btn quiet" onClick={() => camRef.current.click()}><Icon name="camera" size={18} />{t.takePhoto}</button>
            {preview && !busy && <button type="button" className="btn link" onClick={() => inputRef.current.click()}>{t.change}</button>}
          </div>
          <p className="fineprint">{t.disclaimer}</p>
          {err && <p className="note bad" role="alert">{err}</p>}
        </div>
      </section>

      {res && (
        <section className="result" ref={resultRef} aria-live="polite">
          {res.demo_mode && <p className="note warn">{t.demo}</p>}
          {res.ood && <p className="note warn">{res.not_leaf ? t.notLeafModel : t.ood} {t.notSaved}</p>}
          {res.low_confidence && !res.ood && <p className="note warn">{t.lowconf}</p>}
          {res.detected_crop && meta.crops[res.detected_crop] && (
            <p className="note warn">{t.mismatch.replace("{crop}", pick(meta.crops[res.detected_crop].name, lang))}</p>
          )}
          {res.ood ? (<>
            {!res.not_leaf && <AffectedAreas data={res.affected} lang={lang} />}
            <div className="advice">
              <div>
                <h3>{t.oodGuesses}</h3>
                <ul className="odds">
                  {res.top3.map((x) => (
                    <li key={`${x.crop}-${x.disease}`}><span>{meta.crops[x.crop] ? `${pick(meta.crops[x.crop].name, lang)}: ` : ""}{pick(x.name, lang)}</span><b>{Math.round(x.prob * 100)}%</b><i style={{ width: `${Math.round(x.prob * 100)}%` }} /></li>
                  ))}
                </ul>
              </div>
            </div>
          </>) : (<>
          <div className="result-grid">
            <div className="verdict">
              <Gauge score={res.risk.score} level={res.risk.level} label={`${t.risk}: ${t[res.risk.level]}`} caption={t.of100} />
              <HealthGrade health={res.risk.health} t={t} />
              <h2>{pick(res.disease_name, lang)}</h2>
              <p className="muted">{pick(meta.crops[res.crop].name, lang)}, {t.confidence.toLowerCase()} {Math.round(res.confidence * 100)}%</p>

              <div className="sev">
                <div className="sev-head"><span>{t.severity}</span><b>{t[res.severity.label]}, {sevPct.toFixed(1)}%</b></div>
                <div className="sev-bar"><span style={{ width: `${Math.min(100, sevPct)}%` }} /><i style={{ left: "10%" }} /><i style={{ left: "30%" }} /></div>
              </div>
              {res.disease !== "healthy" && res.risk.stage_factor !== 1 && (
                <p className="stage-note">{res.risk.stage_factor > 1 ? t.stageUp : t.stageDown}</p>
              )}
            </div>

            <Compare before={preview} after={`data:image/png;base64,${res.heatmap_png_b64}`} t={t} />
          </div>

          <AffectedAreas data={res.affected} lang={lang} />

          <FieldConditions res={res} meta={meta} lang={lang} t={t} />

          <div className="advice">
            <div>
              <h3>{t.advice}</h3>
              <p>{pick(res.advice, lang)}</p>
              {onGuide && res.disease !== "healthy" && <button className="btn quiet" onClick={() => onGuide(res.crop, res.disease)}><Icon name="check" size={18} />{t.readGuide}</button>}
              <button className="btn quiet" onClick={speak}><Icon name={speaking ? "stop" : "speaker"} size={18} />{speaking ? t.stop : t.listen}</button>
              {voiceErr && <p className="note bad" role="alert">{voiceErr}</p>}
            </div>
            <div>
              <h3>{t.other}</h3>
              <ul className="odds">
                {res.top3.map((x) => (
                  <li key={`${x.crop}-${x.disease}`}><span>{res.auto_detected ? `${pick(meta.crops[x.crop].name, lang)}: ` : ""}{pick(x.name, lang)}</span><b>{Math.round(x.prob * 100)}%</b><i style={{ width: `${Math.round(x.prob * 100)}%` }} /></li>
                ))}
              </ul>
            </div>
          </div>
          </>)}
        </section>
      )}
    </>
  );
}
