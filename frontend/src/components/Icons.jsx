// Small hand-drawn SVG marks: crops, logo and a few UI glyphs. No icon library needed.
export function CropIcon({ crop }) {
  const common = { viewBox: "0 0 48 48", width: 44, height: 44, "aria-hidden": true };
  if (crop === "auto") return (
    <svg {...common} fill="none" strokeLinecap="round" strokeLinejoin="round"><path d="M10 38C10 20 22 9 40 8c0 18-10 30-27 30" fill="#2F7D32" opacity=".9" /><path d="M10 40C18 30 26 22 36 14" stroke="#fff" strokeWidth="2" /><circle cx="37" cy="37" r="7" stroke="#E3A008" strokeWidth="2.5" /><path d="m42 42 4 4" stroke="#E3A008" strokeWidth="2.5" /></svg>);
  if (crop === "tomato") return (
    <svg {...common}><circle cx="24" cy="27" r="15" fill="#C8372D" /><path d="M24 14c-3-4-8-3-9-1 3 0 5 1 6 3-3 0-5 2-5 4 3-2 6-2 8 0 2-2 5-2 8 0 0-2-2-4-5-4 1-2 3-3 6-3-1-2-6-3-9 1z" fill="#2F7D32" /><ellipse cx="18" cy="23" rx="3" ry="5" fill="#fff" opacity=".22" /></svg>);
  if (crop === "potato") return (
    <svg {...common}><path d="M9 27c0-9 8-15 17-14s14 8 13 15-9 11-18 10S9 34 9 27z" fill="#B88A52" /><g fill="#7A552B"><circle cx="18" cy="24" r="1.4" /><circle cx="27" cy="20" r="1.2" /><circle cx="31" cy="29" r="1.4" /><circle cx="22" cy="32" r="1.1" /></g><path d="M14 22c2-4 6-6 10-6" stroke="#fff" strokeWidth="2" strokeLinecap="round" fill="none" opacity=".3" /></svg>);
  if (crop === "rice") return (
    <svg {...common} fill="none" strokeLinecap="round"><path d="M22 44C22 28 26 16 38 8" stroke="#2F7D32" strokeWidth="2.5" /><path d="M22 44c0-10-3-18-10-24" stroke="#2F7D32" strokeWidth="2.5" /><g fill="#E3A008">{[[38, 9], [35, 14], [39, 16], [32, 19], [36, 22], [30, 25], [34, 28]].map(([x, y], i) => <ellipse key={i} cx={x} cy={y} rx="2.2" ry="3.4" transform={`rotate(35 ${x} ${y})`} />)}</g></svg>);
  return (
    <svg {...common} fill="none" strokeLinecap="round"><path d="M24 46V20" stroke="#B07A12" strokeWidth="2.5" /><g fill="#E3A008">{[8, 15, 22, 29].map((y, i) => (<g key={i}><ellipse cx="19" cy={y + 2} rx="3" ry="5.2" transform={`rotate(-28 19 ${y + 2})`} /><ellipse cx="29" cy={y + 2} rx="3" ry="5.2" transform={`rotate(28 29 ${y + 2})`} /></g>))}<ellipse cx="24" cy="5" rx="3" ry="5" /></g></svg>);
}

export const Logo = () => (
  <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true">
    <path d="M27 4C13 4 5 11 5 21c0 2 .4 3.6 1 5C9 15 16 10 23 8 15 12 10 19 8 28h3c1-3 2-5 4-7 9 0 13-7 12-17z" fill="currentColor" />
  </svg>);

const P = {
  camera: "M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1zm8 3a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7z",
  pin: "M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 4.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5z",
  speaker: "M4 9v6h4l5 4V5L8 9H4zm12.5 3a4 4 0 0 0-2-3.5v7a4 4 0 0 0 2-3.5zM14.5 4v2a6.5 6.5 0 0 1 0 12v2a8.5 8.5 0 0 0 0-16z",
  stop: "M6 6h12v12H6z",
  chat: "M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H9l-5 4V5a1 1 0 0 1 1-1z",
  close: "M6.4 5 12 10.6 17.6 5 19 6.4 13.4 12l5.6 5.6-1.4 1.4-5.6-5.6L6.4 19 5 17.6 10.6 12 5 6.4z",
  check: "M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z",
};
export const Icon = ({ name, size = 20 }) => (
  <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" fill="currentColor" fillRule="evenodd"><path d={P[name]} /></svg>);
