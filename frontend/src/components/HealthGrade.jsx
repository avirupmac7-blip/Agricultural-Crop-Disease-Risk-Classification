import { GRADES, gradeOf } from "../i18n.js";

// Leaf health out of 100 (100 minus the risk value) shown on a five-step scale.
export default function HealthGrade({ health, t }) {
  const grade = gradeOf(health);
  return (
    <div className={`health ${grade}`}>
      <div className="health-head">
        <span>{t.health}</span>
        <b>{health}<small>/100</small></b>
        <em className="health-grade">{t[grade]}</em>
      </div>
      <ol className="health-scale" aria-label={t.healthOf}>
        {GRADES.map((g) => <li key={g} className={g === grade ? "on" : ""} data-g={g}><span>{t[g]}</span></li>)}
      </ol>
      <p className="fineprint">{t.gradeNote}</p>
    </div>
  );
}
