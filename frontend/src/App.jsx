import { useEffect, useState } from "react";
import { LANGS, STR } from "./i18n.js";
import { getCrops } from "./api.js";
import Scan from "./components/Scan.jsx";
import History from "./components/History.jsx";
import OutbreakMap from "./components/OutbreakMap.jsx";
import Chat from "./components/Chat.jsx";

export default function App() {
  const [lang, setLang] = useState(localStorage.getItem("lang") || "en");
  const [tab, setTab] = useState("scan");
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState("");
  const [lastResult, setLastResult] = useState(null);
  const t = STR[lang];

  useEffect(() => { localStorage.setItem("lang", lang); document.documentElement.lang = lang; }, [lang]);
  useEffect(() => { getCrops().then(setMeta).catch((e) => setError(e.message)); }, []);

  return (
    <div className="app">
      <header>
        <div><h1>🌿 {t.app}</h1><p>{t.tagline}</p></div>
        <select aria-label="Language" value={lang} onChange={(e) => setLang(e.target.value)}>
          {Object.entries(LANGS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </header>
      <nav>
        {["scan", "history", "map"].map((k) => (
          <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{t[k]}</button>
        ))}
      </nav>
      <main>
        {error && <div className="banner bad">API not reachable: {error}. Start the backend on port 8000.</div>}
        {meta && tab === "scan" && <Scan meta={meta} lang={lang} t={t} onResult={setLastResult} />}
        {tab === "history" && <History meta={meta} lang={lang} t={t} />}
        {tab === "map" && <OutbreakMap meta={meta} lang={lang} t={t} />}
      </main>
      <Chat lang={lang} t={t} context={lastResult && { crop: lastResult.crop, disease: lastResult.disease }} />
    </div>
  );
}
