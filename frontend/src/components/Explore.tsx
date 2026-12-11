import type { Alternative, EmployeeView } from '../types';
import { BAND_CHIP, Progress } from './ui';

export function ExplorePanel({ view, busy, onChoose }: {
  view: EmployeeView;
  busy: boolean;
  onChoose: (roleId: string) => void;
}) {
  const current = view.quest.target.role_id;
  const peers = view.quest.peers;

  const card = (role: Alternative | null, isCurrent: boolean) => {
    const title = isCurrent ? view.quest.target.title : role!.title;
    const roleId = isCurrent ? current : role!.role_id;
    const fit = isCurrent ? view.readiness.percent : role!.readiness_percent;
    const band = isCurrent ? view.readiness.band : role!.band;
    const gaps = isCurrent ? view.quest.gaps.gap_count : role!.gap_count;
    const steps = isCurrent ? (view.route?.steps ?? 1) : role!.steps;
    const family = isCurrent ? view.quest.target.family_label : role!.family_label;
    const grade = isCurrent ? view.quest.target.grade : role!.grade;
    const summary = isCurrent ? view.quest.target.summary : role!.summary;
    return (
      <button
        key={roleId}
        className={`role-card${isCurrent ? ' is-current' : ''}`}
        disabled={busy}
        onClick={() => !isCurrent && onChoose(roleId)}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
          <h4>{title}</h4>
          <span className={`chip ${BAND_CHIP[band]}`}>{fit.toFixed(0)}%</span>
        </div>
        <div className="tiny muted">{family} · grade {grade}</div>
        <Progress value={fit / 100} slim />
        <p className="tiny" style={{ color: 'var(--ink-2)' }}>{summary}</p>
        <div className="chip-row">
          <span className="chip">{steps} move{steps === 1 ? '' : 's'} away</span>
          <span className="chip">{gaps} skill gap{gaps === 1 ? '' : 's'}</span>
          {isCurrent
            ? <span className="chip chip-brand">current goal</span>
            : <span className="chip">set as goal</span>}
        </div>
      </button>
    );
  };

  return (
    <div className="column">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Where else could you go?</h2>
            <div className="sub">
              Every role within two moves of {view.employee.role_title}, scored the same
              way as your current goal. Choosing one rebuilds the whole quest around it.
            </div>
          </div>
        </div>
        <div className="card-body">
          <div className="role-grid">
            {card(null, true)}
            {view.alternatives.map((role) => card(role, false))}
          </div>
        </div>
      </section>

      {view.route && view.route.steps > 1 && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2>The route people actually take</h2>
              <div className="sub">
                Most-travelled path from your role, weighted by moves recorded in the
                organisation, not the shortest line on a chart.
              </div>
            </div>
            <span className="chip">{view.route.months} months typical</span>
          </div>
          <div className="card-body">
            <div className="journey-line" style={{ background: 'var(--surface)' }}>
              {view.route.roles.map((role, index) => (
                <span key={role.role_id} style={{ display: 'contents' }}>
                  {index > 0 && (
                    <span style={{ display: 'grid', justifyItems: 'center', padding: '0 4px' }}>
                      <span className="tiny muted mono">
                        {view.route!.edges[index - 1].typical_months}m
                      </span>
                      <span className="journey-arrow" aria-hidden="true">→</span>
                      <span className="tiny muted">
                        {view.route!.edges[index - 1].observed_moves} moves
                      </span>
                    </span>
                  )}
                  <div className="journey-node">
                    <span className="jn-label">
                      {index === 0 ? 'now' : index === view.route!.roles.length - 1 ? 'goal' : 'step'}
                    </span>
                    <span className="jn-title">{role.title}</span>
                    <span className="tiny muted">grade {role.grade}</span>
                  </div>
                </span>
              ))}
            </div>
          </div>
        </section>
      )}

      <section className="card">
        <div className="card-head">
          <div>
            <h2>How others reached {view.quest.target.title}</h2>
            <div className="sub">
              {peers.reliable
                ? `From ${peers.sample} recorded moves into this role.`
                : `Only ${peers.sample} recorded moves — too few to quote percentages, so the plan uses the role's published requirements instead.`}
            </div>
          </div>
        </div>
        {peers.reliable && (
          <div className="card-body" style={{ display: 'grid', gap: 16 }}>
            <div className="stat-grid">
              <div className="stat">
                <div className="stat-label">Time in prior role</div>
                <div className="stat-value">{peers.typical_months_in_prior_role}<span style={{ fontSize: 13 }}> months</span></div>
                <div className="stat-note">median before the move</div>
              </div>
              <div className="stat">
                <div className="stat-label">Performance at move</div>
                <div className="stat-value">{peers.typical_performance}</div>
                <div className="stat-note">median rating out of 5</div>
              </div>
              <div className="stat">
                <div className="stat-label">Recorded moves</div>
                <div className="stat-value">{peers.sample}</div>
                <div className="stat-note">people in the history</div>
              </div>
            </div>

            {peers.common_prior_roles.length > 0 && (
              <div>
                <div className="section-label">They came from</div>
                <table className="table">
                  <thead>
                    <tr><th>Role</th><th className="num">Share</th><th className="num">Months there</th></tr>
                  </thead>
                  <tbody>
                    {peers.common_prior_roles.map((row) => (
                      <tr key={row.role_id}>
                        <td>{row.title}</td>
                        <td className="num">{Math.round(row.share * 100)}%</td>
                        <td className="num">{row.median_months_before_move ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {peers.common_activities.length > 0 && (
              <div>
                <div className="section-label">What they had done first</div>
                <div className="bars">
                  {peers.common_activities.map((row) => (
                    <div className="bar-row" key={row.activity_id}>
                      <span>{row.title}</span>
                      <span className="bar-track">
                        <span className="bar-fill" style={{ width: `${row.share * 100}%` }} />
                      </span>
                      <span className="bar-value">{Math.round(row.share * 100)}%</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
