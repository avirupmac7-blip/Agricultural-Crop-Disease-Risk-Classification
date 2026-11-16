import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { getOutbreaks, seedOutbreaks } from "../api.js";
import { pick } from "../i18n.js";

export default function OutbreakMap({ meta, lang, t }) {
  const el = useRef(), map = useRef(), layer = useRef();
  const [clusters, setClusters] = useState([]);
  const load = () => getOutbreaks().then((d) => setClusters(d.clusters)).catch(() => {});
  useEffect(() => { load(); }, []);

  useEffect(() => {
    if (!map.current) {
      map.current = L.map(el.current).setView([20.6, 78.9], 5);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(map.current);
      layer.current = L.layerGroup().addTo(map.current);
    }
    layer.current.clearLayers();
    clusters.forEach((c) => {
      const dn = pick(meta?.crops[c.crop]?.diseases[c.disease]?.name, lang) || c.disease;
      const cn = pick(meta?.crops[c.crop]?.name, lang) || c.crop;
      const color = c.avg_risk >= 0.65 ? "#c62828" : c.avg_risk >= 0.35 ? "#ef8f00" : "#2e7d32";
      L.circleMarker([c.lat, c.lon], { radius: 8 + Math.min(c.cases, 12) * 2, color, fillColor: color, fillOpacity: 0.45 })
        .bindPopup(`<b>${cn}: ${dn}</b><br>${c.cases} ${t.cases}`).addTo(layer.current);
    });
  }, [clusters, lang, meta]);
  useEffect(() => () => { map.current?.remove(); map.current = null; }, []);

  return (
    <section>
      <div className="card">
        <p className="muted">{t.mapNote}</p>
        <div ref={el} className="map" />
        <button className="ghost" onClick={() => seedOutbreaks().then(load)}>{t.loadSample}</button>
      </div>
    </section>
  );
}
