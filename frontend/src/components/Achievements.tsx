import type { EmployeeView } from '../types';
import { Icon, Progress, TYPE_ICON } from './ui';

export function AchievementsPanel({ view, leaderboard }: {
  view: EmployeeView;
  leaderboard: { rank: number; label: string; is_you: boolean; xp: number; activities: number }[];
}) {
  const { progression, feed } = view;
  const xp = progression.xp;

  return (
    <div className="column">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Level {progression.level} · {progression.level_title}</h2>
            <div className="sub">
              {progression.xp_for_next_level
                ? `${progression.xp_for_next_level - progression.xp_into_level} XP to ${progression.next_level_title}`
                : 'Top level reached'}
            </div>
          </div>
          <span className="chip chip-brand mono">{xp.total} XP</span>
        </div>
        <div className="card-body" style={{ display: 'grid', gap: 16 }}>
          <Progress value={progression.level_progress} />
          <div className="stat-grid">
            <div className="stat">
              <div className="stat-label">From activities</div>
              <div className="stat-value">{xp.from_activities}</div>
              <div className="stat-note">courses, assessments, secondments</div>
            </div>
            <div className="stat">
              <div className="stat-label">From achievements</div>
              <div className="stat-value">{xp.from_badges}</div>
              <div className="stat-note">{progression.badges_earned} badges earned</div>
            </div>
            <div className="stat">
              <div className="stat-label">From quest stages</div>
              <div className="stat-value">{xp.from_stages}</div>
              <div className="stat-note">stages fully completed</div>
            </div>
            <div className="stat">
              <div className="stat-label">From consistency</div>
              <div className="stat-value">{xp.from_streak}</div>
              <div className="stat-note">{progression.streak_months}-month streak</div>
            </div>
          </div>

          <div>
            <div className="section-label">Levels</div>
            <div className="ladder">
              {progression.levels.map((level) => (
                <div key={level.level} className={`ladder-row${
                  level.level === progression.level ? ' is-current'
                    : level.level < progression.level ? ' is-passed' : ''}`}>
                  <span className="mono">{level.level}</span>
                  <span>{level.title}</span>
                  <span className="mono muted">{level.xp} XP</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>Achievements</h2>
            <div className="sub">
              {progression.badges_earned} of {progression.badges_total} earned.
              Recognition is for development you chose to do, never for outcomes
              outside your control.
            </div>
          </div>
        </div>
        <div className="card-body">
          <div className="badge-grid">
            {progression.badges.map((badge) => (
              <div key={badge.id} className={`badge${badge.earned ? ' is-earned' : ''}`}>
                <div className={`badge-icon ${badge.tier}`}>
                  <Icon name={badge.earned ? badge.icon : 'lock'} size={21} />
                </div>
                <div className="badge-title">{badge.title}</div>
                <div className="badge-detail">
                  {badge.earned ? badge.detail : badge.description}
                </div>
                <div className="tiny muted">{badge.tier} · {badge.xp} XP</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <section className="card">
          <div className="card-head">
            <div>
              <h2>Your grade, anonymised</h2>
              <div className="sub">
                Development activity among people at grade {progression.cohort.grade ?? '—'}.
                Names other than yours are withheld by design.
              </div>
            </div>
          </div>
          <div className="card-body">
            {leaderboard.length ? (
              <table className="table">
                <thead>
                  <tr><th>#</th><th>Colleague</th><th className="num">XP</th><th className="num">Activities</th></tr>
                </thead>
                <tbody>
                  {leaderboard.map((row) => (
                    <tr key={`${row.rank}-${row.label}`} className={row.is_you ? 'is-you' : ''}>
                      <td className="mono">{row.rank}</td>
                      <td>{row.label}</td>
                      <td className="num">{row.xp}</td>
                      <td className="num">{row.activities}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <p className="empty">Cohort too small to compare.</p>}
          </div>
        </section>

        <section className="card">
          <div className="card-head">
            <div>
              <h2>Recent history</h2>
              <div className="sub">What you have completed and where you have worked.</div>
            </div>
          </div>
          <div className="card-body">
            <div className="feed">
              {feed.map((item, index) => (
                <div className="feed-row" key={`${item.title}-${index}`}>
                  <span className="feed-icon">
                    <Icon name={TYPE_ICON[item.type] ?? 'course'} size={15} />
                  </span>
                  <span>
                    <div style={{ fontSize: 13.5, fontWeight: 560 }}>{item.title}</div>
                    <div className="tiny muted">
                      {item.type_label} · {item.months_ago === 0 ? 'this month' : `${item.months_ago} months ago`}
                      {item.score ? ` · scored ${item.score}` : ''}
                    </div>
                  </span>
                  <span className="mono tiny muted">{item.xp ? `+${item.xp}` : ''}</span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
