import type { EmployeeView } from '../types';
import { BAND_CHIP, Icon, Progress, RingGauge, initials, weeksLabel } from './ui';

export function Hero({ view, onChangeTarget, onExplainLikelihood }: {
  view: EmployeeView;
  onChangeTarget: () => void;
  onExplainLikelihood: () => void;
}) {
  const { employee, quest, readiness, progression, route, projection } = view;
  const competition = readiness.competition;

  return (
    <section className="card card-pad hero">
      <div className="hero-left">
        <div className="hero-person">
          <div className="avatar lg">{initials(employee.name)}</div>
          <div>
            <div className="hero-name">{employee.name}</div>
            <div className="hero-role">
              {employee.role_title} · grade {employee.grade} · {employee.department}
              {' · '}{employee.location}
            </div>
          </div>
          <div style={{ marginLeft: 'auto' }} className="chip-row">
            <span className="chip">{employee.months_in_role} months in role</span>
            <span className="chip">rating {employee.performance.toFixed(1)}</span>
            {progression.streak_months >= 2 && (
              <span className="chip chip-brand">
                <Icon name="pulse" size={12} />{progression.streak_months}-month streak
              </span>
            )}
          </div>
        </div>

        <div className="journey-line">
          <div className="journey-node">
            <span className="jn-label">Today</span>
            <span className="jn-title">{employee.role_title}</span>
          </div>
          {route && route.roles.slice(1).map((role, index) => (
            <span key={role.role_id} style={{ display: 'contents' }}>
              <span className="journey-arrow" aria-hidden="true">→</span>
              {index < route.roles.length - 2 && (
                <span className="journey-step">{role.title}</span>
              )}
              {index === route.roles.length - 2 && (
                <div className="journey-node">
                  <span className="jn-label">Goal</span>
                  <span className="jn-title">{role.title}</span>
                </div>
              )}
            </span>
          ))}
          {!route && (
            <>
              <span className="journey-arrow" aria-hidden="true">→</span>
              <div className="journey-node">
                <span className="jn-label">Goal</span>
                <span className="jn-title">{quest.target.title}</span>
              </div>
            </>
          )}
          <button className="btn btn-sm btn-ghost" onClick={onChangeTarget}
            style={{ marginLeft: 'auto' }}>
            <Icon name="target" size={14} />Change goal
          </button>
        </div>

        <div className="hero-metrics">
          <div className="metric-block" style={{ minWidth: 150 }}>
            <div className="metric-label">Quest progress</div>
            <div className="metric-value">
              {quest.totals.done}<span className="muted" style={{ fontSize: 15 }}> / {quest.totals.steps}</span>
            </div>
            <Progress value={quest.totals.progress} />
            <div className="metric-note">
              {quest.totals.remaining} steps left · {weeksLabel(quest.totals.weeks_remaining)} of activity
            </div>
          </div>

          <div className="metric-block">
            <div className="metric-label">12-month likelihood</div>
            <div className="metric-value">{readiness.likelihood_percent}%</div>
            <button className="btn btn-sm btn-ghost" onClick={onExplainLikelihood}
              style={{ paddingLeft: 0 }}>
              <Icon name="info" size={13} />why lower
            </button>
          </div>

          {competition?.available && (
            <div className="metric-block">
              <div className="metric-label">Candidate pool</div>
              <div className="metric-value">#{competition.rank}</div>
              <div className="metric-note">
                of {competition.candidates} people in feeder roles
              </div>
            </div>
          )}

          <div className="metric-block">
            <div className="metric-label">If nothing changes</div>
            <div className="metric-value">{projection.if_nothing_changes}%</div>
            <div className="metric-note">fit in {projection.months} months</div>
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gap: 10, justifyItems: 'center' }}>
        <RingGauge
          value={readiness.percent}
          label="role fit"
          caption={`${quest.target.title} · ${readiness.band_label}`}
        />
        <span className={`chip ${BAND_CHIP[readiness.band]}`}>{readiness.band}</span>
      </div>
    </section>
  );
}
