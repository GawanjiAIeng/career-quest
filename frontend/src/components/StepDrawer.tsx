import type { EmployeeView, QuestStep } from '../types';
import { Icon, TYPE_ICON, weeksLabel } from './ui';

export function StepDrawer({ step, view, busy, onClose, onComplete, onAsk }: {
  step: QuestStep;
  view: EmployeeView;
  busy: boolean;
  onClose: () => void;
  onComplete: (activityId: string) => void;
  onAsk: (question: string) => void;
}) {
  const impact = view.next_actions.find((a) => a.activity_id === step.id);
  const peers = view.quest.peers;
  const isActivity = step.kind === 'activity';

  return (
    <div className="drawer-backdrop" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <aside className="drawer" role="dialog" aria-label={step.title}>
        <div className="drawer-head">
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
            <div className="badge-icon" style={{ width: 38, height: 38 }}>
              <Icon name={isActivity ? (TYPE_ICON[step.type ?? 'course'] ?? 'course') : 'flag'} size={19} />
            </div>
            <div style={{ flex: 1 }}>
              <h2 style={{ fontSize: 17 }}>{step.title}</h2>
              <div className="small muted">
                {isActivity
                  ? `${step.type_label} · ${step.provider}`
                  : 'Eligibility requirement'}
              </div>
            </div>
            <button className="icon-btn" onClick={onClose} aria-label="Close">
              <Icon name="close" size={18} />
            </button>
          </div>
          <div className="chip-row" style={{ marginTop: 11 }}>
            {step.status === 'done' && <span className="chip chip-good">completed</span>}
            {step.status === 'locked' && <span className="chip chip-warning">locked</span>}
            {step.status === 'available' && <span className="chip chip-brand">available now</span>}
            {step.status === 'pending' && <span className="chip chip-serious">not met yet</span>}
            {step.is_gate && <span className="chip chip-warning">required gate</span>}
            {step.xp > 0 && <span className="chip">{step.xp} XP</span>}
          </div>
        </div>

        <div className="drawer-body">
          <div>
            <div className="section-label">Why this matters</div>
            <p className="small">{step.why}</p>
          </div>

          {step.summary && (
            <div>
              <div className="section-label">What it involves</div>
              <p className="small">{step.summary}</p>
            </div>
          )}

          {impact && step.status !== 'done' && (
            <div className="stat" style={{ background: 'var(--brand-tint)', borderColor: '#cde5e1' }}>
              <div className="stat-label">Effect on your role fit</div>
              <div className="stat-value">
                {impact.before}% <span className="muted">→</span> {impact.after}%
                <span style={{ fontSize: 14, color: 'var(--brand-dark)' }}> (+{impact.delta.toFixed(1)})</span>
              </div>
              <div className="stat-note">
                Modelled by re-scoring you with this completed, everything else held constant.
              </div>
            </div>
          )}

          {isActivity && (
            <div>
              <div className="section-label">Commitment</div>
              <dl className="kv">
                <dt>Elapsed time</dt><dd>{weeksLabel(step.weeks)}</dd>
                <dt>Your effort</dt><dd>{step.hours ? `${step.hours} hours` : 'full-time secondment'}</dd>
                <dt>Run by</dt><dd style={{ fontFamily: 'var(--sans)' }}>{step.provider}</dd>
                {step.peer_share != null && (
                  <>
                    <dt>Peers who did it</dt>
                    <dd>{Math.round(step.peer_share * 100)}% of {peers.sample}</dd>
                  </>
                )}
              </dl>
            </div>
          )}

          {step.skills?.length ? (
            <div>
              <div className="section-label">Skills it develops</div>
              <div className="chip-row">
                {step.skills.map((s) => (
                  <span key={s.skill_id} className={`chip ${s.closes_gap > 0 ? 'chip-brand' : ''}`}>
                    {s.skill} +{s.gain}
                    {s.closes_gap > 0 ? ` · closes ${s.closes_gap}` : ''}
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          {step.blocked_by?.length ? (
            <div>
              <div className="section-label">You need these first</div>
              <div className="chip-row">
                {step.blocked_by.map((b) => <span key={b.id} className="chip chip-warning">{b.title}</span>)}
              </div>
            </div>
          ) : null}
        </div>

        <div className="drawer-foot">
          {isActivity && step.status !== 'done' && (
            <button className="btn btn-primary" disabled={busy || step.status === 'locked'}
              onClick={() => onComplete(step.id)}>
              {busy ? 'Saving…' : 'Mark as completed'}
            </button>
          )}
          <button className="btn" onClick={() => onAsk(`Why does ${step.title} matter?`)}>
            <Icon name="spark" size={14} />Ask the coach
          </button>
        </div>
      </aside>
    </div>
  );
}
