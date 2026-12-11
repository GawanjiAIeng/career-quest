import type { EmployeeView, SkillRow } from '../types';

const MAX_LEVEL = 5;

function SkillBar({ row }: { row: SkillRow }) {
  const current = row.current ?? row.level ?? 0;
  const required = row.required ?? 0;
  const havePct = (current / MAX_LEVEL) * 100;
  const gapPct = required > current ? ((required - current) / MAX_LEVEL) * 100 : 0;
  return (
    <div className="skill-row">
      <span className="skill-name">{row.skill}</span>
      <span className="skill-track">
        <span className="skill-have" style={{ width: `${havePct}%` }} />
        {gapPct > 0 && (
          <span className="skill-gap" style={{ left: `${havePct}%`, width: `${gapPct}%` }} />
        )}
        {required > 0 && (
          <span className="skill-marker" style={{ left: `calc(${(required / MAX_LEVEL) * 100}% - 1px)` }}
            title={`Required: level ${required}`} />
        )}
      </span>
      <span className="skill-value">
        {current}{required ? ` / ${required}` : ''}
      </span>
    </div>
  );
}

export function SkillsPanel({ view }: { view: EmployeeView }) {
  const { skills, quest } = view;
  const gaps = quest.gaps.rows.filter((r) => r.gap > 0);

  return (
    <div className="column">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Skill fit for {quest.target.title}</h2>
            <div className="sub">
              You meet {Math.round(quest.gaps.coverage * 100)}% of the published bar.
              The marker shows the level the role expects; the hatched part is the gap.
            </div>
          </div>
          <span className="chip">{gaps.length} gap{gaps.length === 1 ? '' : 's'}</span>
        </div>
        <div className="card-body">
          {quest.gaps.rows.map((row) => <SkillBar key={row.skill_id} row={row} />)}
          <div className="ticks" style={{ marginTop: 8, paddingLeft: 182 }}>
            {[0, 1, 2, 3, 4, 5].map((level) => (
              <span key={level}>{skills.levels[String(level)] ?? level}</span>
            ))}
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>Your whole profile</h2>
            <div className="sub">Every skill recorded for you, grouped by area.</div>
          </div>
        </div>
        <div className="card-body" style={{ display: 'grid', gap: 18 }}>
          {skills.categories.map((category) => (
            <div key={category.key}>
              <div className="section-label">{category.label}</div>
              {category.skills.map((row) => <SkillBar key={row.skill_id} row={row} />)}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
