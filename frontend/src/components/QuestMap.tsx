import type { EmployeeView, NextAction, QuestStep } from '../types';
import { Icon, TYPE_ICON, weeksLabel } from './ui';

function StepRow({ step, impact, selected, onSelect }: {
  step: QuestStep;
  impact?: NextAction;
  selected: boolean;
  onSelect: (step: QuestStep) => void;
}) {
  const status = step.status;
  const className = [
    'step',
    status === 'done' ? 'is-done' : '',
    status === 'locked' ? 'is-locked' : '',
    selected ? 'is-selected' : '',
  ].filter(Boolean).join(' ');

  return (
    <button className={className} onClick={() => onSelect(step)}>
      <span className="step-check">
        {status === 'done' && <Icon name="check" size={12} />}
        {status === 'locked' && <Icon name="lock" size={11} />}
      </span>
      <span className="step-main">
        <span className="step-title">
          {step.title}
          {step.is_gate && <span className="chip chip-warning">required gate</span>}
          {status === 'locked' && step.blocked_by?.length ? (
            <span className="chip">after {step.blocked_by[0].title}</span>
          ) : null}
        </span>
        <span className="step-meta">
          {step.kind === 'activity' ? (
            <>
              {step.type_label} · {weeksLabel(step.weeks)}
              {step.hours ? ` · ${step.hours}h of your time` : ' · full time'}
              {step.provider ? ` · ${step.provider}` : ''}
              {step.peer_share != null && step.peer_share >= 0.3
                ? ` · ${Math.round(step.peer_share * 100)}% of movers did this`
                : ''}
            </>
          ) : step.detail}
        </span>
        <span className="step-why">{step.why}</span>
      </span>
      <span className="step-side">
        {impact && status !== 'done' && (
          <span className="impact">+{impact.delta.toFixed(1)} fit</span>
        )}
        {step.xp > 0 && status !== 'done' && <span className="step-xp">{step.xp} XP</span>}
        {status === 'done' && <span className="chip chip-good">done</span>}
      </span>
    </button>
  );
}

export function QuestMap({ view, selectedStep, onSelectStep }: {
  view: EmployeeView;
  selectedStep: QuestStep | null;
  onSelectStep: (step: QuestStep) => void;
}) {
  const impacts = new Map(view.next_actions.map((a) => [a.activity_id, a]));
  const stages = view.quest.stages;

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Your journey to {view.quest.target.title}</h2>
          <div className="sub">
            {view.quest.target.summary} Roughly {view.quest.target.openings} of these
            roles open each year.
          </div>
        </div>
        <span className="chip chip-brand">
          {Math.round(view.quest.totals.progress * 100)}% complete
        </span>
      </div>
      <div className="card-body">
        {stages.map((stage, index) => (
          <div key={stage.key} className={`stage is-${stage.status}`}>
            <div className="stage-rail">
              <div className="stage-dot">
                {stage.status === 'complete' ? <Icon name="check" size={13} /> : index + 1}
              </div>
              {index < stages.length - 1 && <div className="stage-connector" />}
            </div>
            <div className="stage-body">
              <div className="stage-title">
                <h3>{stage.title}</h3>
                <span className="chip">{stage.done}/{stage.total} done</span>
                {stage.status === 'active' && <span className="chip chip-brand">you are here</span>}
                {stage.xp > 0 && <span className="tiny muted">{stage.xp} XP available</span>}
              </div>
              <p className="stage-desc">{stage.description}</p>
              <div className="steps">
                {stage.steps.map((step) => (
                  <StepRow
                    key={step.id}
                    step={step}
                    impact={impacts.get(step.id)}
                    selected={selectedStep?.id === step.id}
                    onSelect={onSelectStep}
                  />
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export function NextBest({ view, onSelect }: {
  view: EmployeeView;
  onSelect: (activityId: string) => void;
}) {
  if (!view.next_actions.length) return null;
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>What moves the needle most</h2>
          <div className="sub">
            Each option re-scored as if it were already done, holding everything
            else constant.
          </div>
        </div>
      </div>
      <div className="card-body" style={{ display: 'grid', gap: 9 }}>
        {view.next_actions.map((action) => (
          <button key={action.activity_id} className="step" onClick={() => onSelect(action.activity_id)}>
            <span className="step-check" style={{ border: 'none' }}>
              <Icon name={TYPE_ICON[action.type] ?? 'course'} size={17} />
            </span>
            <span className="step-main">
              <span className="step-title">{action.title}</span>
              <span className="step-meta">
                {action.type_label} · {weeksLabel(action.weeks)}
                {action.hours ? ` · ${action.hours}h` : ''} · {action.xp} XP
              </span>
              <span className="step-why" style={{ marginTop: 7 }}>
                <span className="mono">{action.before}%</span>
                <span className="muted"> → </span>
                <span className="mono" style={{ fontWeight: 650 }}>{action.after}%</span>
                <span className="muted"> role fit</span>
              </span>
            </span>
            <span className="step-side">
              <span className="impact">+{action.delta.toFixed(1)}</span>
              <span className="step-xp">{action.delta_per_week.toFixed(2)}/week</span>
            </span>
          </button>
        ))}
        <p className="tiny muted">{view.next_actions_basis.note}</p>
      </div>
    </section>
  );
}
