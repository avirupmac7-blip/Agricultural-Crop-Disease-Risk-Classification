import { useEffect, useState } from "react";

// Half-dial: 0-35 low, 35-65 medium, 65-100 high (same cut-offs as the backend).
const pt = (v, r = 80) => { const a = Math.PI * (1 - v / 100); return [100 + r * Math.cos(a), 100 - r * Math.sin(a)]; };
const arc = (from, to) => { const [x1, y1] = pt(from), [x2, y2] = pt(to); return `M${x1.toFixed(2)},${y1.toFixed(2)} A80,80 0 0 1 ${x2.toFixed(2)},${y2.toFixed(2)}`; };

export default function Gauge({ score, level, label, caption }) {
  const target = Math.round(score * 100);
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return setShown(target);
    let raf; const start = performance.now(), dur = 900;
    const tick = (now) => {
      const k = Math.min(1, (now - start) / dur), eased = 1 - Math.pow(1 - k, 3);
      setShown(Math.round(target * eased));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);

  return (
    <div className={`gauge ${level}`} role="img" aria-label={`${label}: ${target} ${caption}`}>
      <svg viewBox="0 0 200 112">
        <path d={arc(0, 34)} className="seg low" /><path d={arc(36, 64)} className="seg medium" /><path d={arc(66, 100)} className="seg high" />
        <g style={{ transform: `rotate(${-90 + shown * 1.8}deg)`, transformOrigin: "100px 100px" }}>
          <path d="M100 100 L97 96 L100 30 L103 96 Z" className="needle" />
        </g>
        <circle cx="100" cy="100" r="7" className="hub" />
      </svg>
      <p className="gauge-read"><b>{shown}</b><span>{caption}</span></p>
      <p className="gauge-level">{label}</p>
    </div>
  );
}
