import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { getOutbreaks, seedOutbreaks } from "../api.js";
import { pick } from "../i18n.js";

const COLOR = { low: "#2F7D32", medium: "#D98A00", high: "#B8321F" };
const level = (r) => (r >= 0.65 ? "high" : r >= 0.35 ? "medium" : "low");

export default function OutbreakMap({ meta, lang, t }) {
  const el = useRef(), map = useRef(), layer = useRef();
  const [clusters, setClusters] = useState([]);
  const load = () => getOutbreaks().then((d) => setClusters(d.clusters)).catch(() => {});
  useEffect(() => { load(); }, []);

  useEffect(() => {
    if (!map.current) {
      map.current = L.map(el.current, { scrollWheelZoom: false }).setView([21.5, 78.9], 5);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(map.current);
      layer.current = L.layerGroup().addTo(map.current);
    }
    layer.current.clearLayers();
    clusters.forEach((c) => {
      const dn = pick(meta?.crops[c.crop]?.diseases[c.disease]?.name, lang) || c.disease;
      const cn = pick(meta?.crops[c.crop]?.name, lang) || c.crop;
      const lv = level(c.avg_risk), color = COLOR[lv];
      const r = 9 + Math.min(c.cases, 12) * 2;
      if (lv === "high") L.circleMarker([c.lat, c.lon], { radius: r, color, weight: 2, fill: false, className: "pulse", interactive: false }).addTo(layer.current);
      L.circleMarker([c.lat, c.lon], { radius: r, color: "#fff", weight: 2, fillColor: color, fillOpacity: 0.85 })
        .bindPopup(`<b>${dn}</b><br>${cn}<br>${c.cases} ${t.cases}${c.has_sample ? "<br><i>sample data</i>" : ""}`).addTo(layer.current);
    });
  }, [clusters, lang, meta]);
  useEffect(() => () => { map.current?.remove(); map.current = null; }, []);

  return (
    <section className="page">
      <div className="page-head"><h1>{t.map}</h1><button className="btn quiet" onClick={() => seedOutbreaks().then(load)}>{t.loadSample}</button></div>
      <p className="muted">{t.mapNote}</p>
      <div className="map-wrap">
        <div ref={el} className="map" />
        <div className="legend"><span>{t.legend}</span>
          {["low", "medium", "high"].map((k) => <span key={k}><i style={{ background: COLOR[k] }} />{t[k]}</span>)}
        </div>
      </div>
    </section>
  );
}
