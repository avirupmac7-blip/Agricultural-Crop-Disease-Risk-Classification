import { useEffect, useRef, useState } from "react";
import { chat } from "../api.js";

export default function Chat({ lang, t, context }) {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef();
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, open]);

  const send = async (e) => {
    e.preventDefault();
    const m = text.trim(); if (!m) return;
    setText(""); setMsgs((x) => [...x, { who: "me", text: m }]); setBusy(true);
    try { const r = await chat(m, lang, context); setMsgs((x) => [...x, { who: "bot", text: r.reply }]); }
    catch { setMsgs((x) => [...x, { who: "bot", text: t.error }]); }
    setBusy(false);
  };

  return (
    <>
      <button className="fab" onClick={() => setOpen(!open)} aria-label={t.chat}>{open ? "✕" : "💬"}</button>
      {open && (
        <div className="chat">
          <div className="chat-head">{t.chat}</div>
          <div className="chat-body">
            {msgs.map((m, i) => <div key={i} className={`msg ${m.who}`}>{m.text}</div>)}
            <div ref={end} />
          </div>
          <form onSubmit={send}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={t.placeholder} />
            <button className="primary" disabled={busy}>{t.send}</button>
          </form>
        </div>
      )}
    </>
  );
}
