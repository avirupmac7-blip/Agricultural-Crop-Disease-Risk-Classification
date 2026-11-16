import { useEffect, useRef, useState } from "react";
import { chat } from "../api.js";
import { pick } from "../i18n.js";
import { Icon } from "./Icons.jsx";

export default function Chat({ meta, lang, t, context }) {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef(), input = useRef();
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy, open]);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);

  // Example questions built from the crop registry, in the current language.
  const ideas = meta ? [["tomato", "late_blight"], ["rice", "leaf_blast"], ["wheat", "leaf_rust"]]
    .filter(([c, d]) => meta.crops[c]?.diseases[d])
    .map(([c, d]) => `${pick(meta.crops[c].name, lang)} ${pick(meta.crops[c].diseases[d].name, lang)}`) : [];

  const ask = async (m) => {
    m = m.trim(); if (!m || busy) return;
    setText(""); setMsgs((x) => [...x, { who: "me", text: m }]); setBusy(true);
    try { const r = await chat(m, lang, context); setMsgs((x) => [...x, { who: "bot", text: r.reply }]); }
    catch { setMsgs((x) => [...x, { who: "bot", text: t.error }]); }
    setBusy(false);
  };

  return (
    <>
      <button className="fab" onClick={() => setOpen(!open)} aria-expanded={open} aria-label={t.chat}><Icon name={open ? "close" : "chat"} size={24} /></button>
      {open && (
        <div className="chat" role="dialog" aria-label={t.chat}>
          <div className="chat-head">{t.chat}</div>
          <div className="chat-body">
            {msgs.length === 0 && (
              <div className="ideas"><p>{t.tryAsking}</p>{ideas.map((q) => <button key={q} onClick={() => ask(q)}>{q}</button>)}</div>
            )}
            {msgs.map((m, i) => <div key={i} className={`msg ${m.who}`}>{m.text}</div>)}
            {busy && <div className="msg bot typing" aria-label="typing"><i /><i /><i /></div>}
            <div ref={end} />
          </div>
          <form onSubmit={(e) => { e.preventDefault(); ask(text); }}>
            <input ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder={t.placeholder} aria-label={t.chat} />
            <button className="btn primary" disabled={busy || !text.trim()}>{t.send}</button>
          </form>
        </div>
      )}
    </>
  );
}
