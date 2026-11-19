import { useEffect, useState } from "react";
import { LANGS, STR } from "./i18n.js";
import { getCrops } from "./api.js";
import Scan from "./components/Scan.jsx";
import History from "./components/History.jsx";
import OutbreakMap from "./components/OutbreakMap.jsx";
import Guide from "./components/Guide.jsx";
import Chat from "./components/Chat.jsx";
import { Logo } from "./components/Icons.jsx";

export default function App() {
  const [lang, setLang] = useState(localStorage.getItem("lang") || "en");
  const [tab, setTab] = useState("scan");
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState("");
  const [lastResult, setLastResult] = useState(null);
  const [focus, setFocus] = useState(null);   // {crop, disease} to open in the Guide
  const openGuide = (crop, disease) => { setFocus({ crop, disease }); setTab("guide"); window.scrollTo(0, 0); };
  const t = STR[lang];

  useEffect(() => { localStorage.setItem("lang", lang); document.documentElement.lang = lang; }, [lang]);
  useEffect(() => { getCrops().then(setMeta).catch((e) => setError(e.message)); }, []);

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/" onClick={(e) => { e.preventDefault(); setTab("scan"); }}><Logo /><span>{t.app}</span></a>
        <nav aria-label="Sections">
          {["scan", "guide", "history", "map"].map((k) => (
            <button key={k} className="tab" aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{t[k]}</button>
          ))}
        </nav>
        <div className="langs" role="group" aria-label="Language">
          {Object.entries(LANGS).map(([k, v]) => (
            <button key={k} lang={k} aria-pressed={lang === k} onClick={() => setLang(k)}>{v}</button>
          ))}
        </div>
      </header>
      <main>
        {error && <p className="note bad">The app cannot reach its server ({error}). Start the backend on port 8000, then reload.</p>}
        {meta && tab === "scan" && <Scan meta={meta} lang={lang} t={t} onResult={setLastResult} onGuide={openGuide} />}
        {tab === "guide" && <Guide lang={lang} t={t} focus={focus} />}
        {tab === "history" && <History meta={meta} lang={lang} t={t} />}
        {tab === "map" && <OutbreakMap meta={meta} lang={lang} t={t} />}
      </main>
      <Chat meta={meta} lang={lang} t={t} context={lastResult && { crop: lastResult.crop, disease: lastResult.disease }} />
    </div>
  );
}
