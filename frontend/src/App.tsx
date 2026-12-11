import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api';
import type {
  ChatTurn, DirectoryEntry, EmployeeView, QuestStep,
} from './types';
import { AchievementsPanel } from './components/Achievements';
import { Assistant } from './components/Assistant';
import { ExplorePanel } from './components/Explore';
import { Hero } from './components/Hero';
import { NextBest, QuestMap } from './components/QuestMap';
import { SkillsPanel } from './components/Skills';
import { StepDrawer } from './components/StepDrawer';
import { Icon, Modal, initials } from './components/ui';

type Tab = 'journey' | 'skills' | 'explore' | 'achievements';

const TABS: { key: Tab; label: string }[] = [
  { key: 'journey', label: 'Journey' },
  { key: 'skills', label: 'Skills' },
  { key: 'explore', label: 'Explore roles' },
  { key: 'achievements', label: 'Achievements' },
];

const GREETING = (name: string) =>
  `Hello ${name.split(' ')[0]}. I can explain any step on your plan, what to do next, `
  + `how long it should take, or how you compare with people who have already made this move.`;

export default function App() {
  const [directory, setDirectory] = useState<DirectoryEntry[]>([]);
  const [employeeId, setEmployeeId] = useState<string>('EMP-P01');
  const [target, setTarget] = useState<string | null>(null);
  const [view, setView] = useState<EmployeeView | null>(null);
  const [stats, setStats] = useState<any>(null);
  const [tab, setTab] = useState<Tab>('journey');
  const [step, setStep] = useState<QuestStep | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<{ id: number; text: string; celebrate?: boolean }[]>([]);
  const [modal, setModal] = useState<null | 'picker' | 'model' | 'context' | 'likelihood'>(null);
  const [modelInfo, setModelInfo] = useState<any>(null);
  const [contextText, setContextText] = useState<string>('');
  const toastId = useRef(0);

  const toast = useCallback((text: string, celebrate = false) => {
    const id = ++toastId.current;
    setToasts((prev) => [...prev, { id, text, celebrate }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4200);
  }, []);

  /* ---------------------------------------------------------- data load */

  useEffect(() => {
    api.employees().then((d) => setDirectory(d.employees)).catch(() => {});
    api.stats().then(setStats).catch(() => {});
  }, []);

  const load = useCallback(async (id: string, roleId: string | null) => {
    try {
      const next = await api.view(id, roleId);
      setView(next);
      setError(null);
      return next;
    } catch (err) {
      setError((err as Error).message);
      return null;
    }
  }, []);

  useEffect(() => {
    load(employeeId, target).then((next) => {
      if (next) {
        setTurns([{ role: 'assistant', content: GREETING(next.employee.name), mode: 'grounded' }]);
        setSuggestions([
          `Why does ${next.quest.stages.find((s) => s.status === 'active')?.steps
            .find((x) => x.status !== 'done')?.title ?? 'this step'} matter?`,
          'What should I do next?',
          'How long until I am ready?',
        ]);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [employeeId, target]);

  /* ------------------------------------------------------------ actions */

  const chooseEmployee = (id: string) => {
    setEmployeeId(id);
    setTarget(null);
    setTab('journey');
    setStep(null);
    setModal(null);
  };

  const chooseTarget = async (roleId: string) => {
    setBusy(true);
    try {
      await api.setTarget(employeeId, roleId);
      setTarget(roleId);
      setTab('journey');
      const next = await load(employeeId, roleId);
      if (next) toast(`Goal set: ${next.quest.target.title}`);
    } catch (err) {
      toast((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const completeActivity = async (activityId: string) => {
    setBusy(true);
    try {
      const result = await api.complete(employeeId, activityId);
      const next = await load(employeeId, target);
      setStep(null);
      toast(
        `${result.activity.title} complete · +${result.xp_gained} XP · fit `
        + `${result.fit_before}% → ${result.fit_after}%`,
        true,
      );
      if (result.levelled_up && next) {
        setTimeout(() => toast(
          `Level ${result.level} — ${next.progression.level_title}!`, true,
        ), 900);
      }
    } catch (err) {
      toast((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const resetDemo = async () => {
    setBusy(true);
    try {
      await api.reset(employeeId);
      await load(employeeId, target);
      toast('Progress reset to the starting state');
    } finally {
      setBusy(false);
    }
  };

  const ask = async (question: string) => {
    setTurns((prev) => [...prev, { role: 'user', content: question }]);
    setAsking(true);
    try {
      const reply = await api.ask(employeeId, question, target, turns);
      setTurns((prev) => [...prev,
        { role: 'assistant', content: reply.answer, mode: reply.mode }]);
      setSuggestions(reply.suggestions);
    } catch (err) {
      setTurns((prev) => [...prev, {
        role: 'assistant', mode: 'grounded',
        content: `I could not answer that one: ${(err as Error).message}`,
      }]);
    } finally {
      setAsking(false);
    }
  };

  const openContext = async () => {
    try {
      const payload = await api.context(employeeId, target);
      setContextText(payload.context);
      setModal('context');
    } catch (err) {
      toast((err as Error).message);
    }
  };

  const openModel = async () => {
    try {
      setModelInfo(await api.model());
      setModal('model');
    } catch (err) {
      toast((err as Error).message);
    }
  };

  /* -------------------------------------------------------------- render */

  const personas = useMemo(() => directory.filter((d) => d.is_persona), [directory]);
  const others = useMemo(() => directory.filter((d) => !d.is_persona), [directory]);

  if (error && !view) {
    return (
      <div className="loading">
        <p>Could not reach the API: {error}</p>
        <p className="small">Is the server running on this port?</p>
      </div>
    );
  }
  if (!view) {
    return <div className="loading"><div className="spinner" /><p>Loading your journey…</p></div>;
  }

  const assistantMode = stats?.assistant_mode === 'llm' ? 'llm' : 'grounded';

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <svg viewBox="0 0 24 24">
              <path d="M4 19V9l8-5 8 5v10" />
              <path d="M9 19v-5h6v5" />
              <circle cx="12" cy="10" r="1.6" />
            </svg>
          </div>
          <div>
            <div className="brand-name">Career Quest</div>
            <div className="brand-sub">development, as a journey</div>
          </div>
        </div>

        <div className="topbar-spacer" />

        <div className="topbar-right">
          <button className="btn btn-sm btn-ghost" onClick={openModel}>
            <Icon name="pulse" size={14} />How this works
          </button>
          <button className="btn btn-sm btn-ghost" onClick={resetDemo} disabled={busy}>
            Reset demo
          </button>
          <div className="level-chip" title={`${view.progression.xp.total} XP`}>
            <span className="lv-num">{view.progression.level}</span>
            <span>
              <span className="lv-title">{view.progression.level_title}</span>
              <br />
              <span className="lv-xp">{view.progression.xp.total} XP</span>
            </span>
          </div>
          <div className="picker">
            <button className="picker-button" onClick={() => setModal(modal === 'picker' ? null : 'picker')}>
              <span className="avatar">{initials(view.employee.name)}</span>
              <span style={{ textAlign: 'left' }}>
                <span style={{ display: 'block', fontSize: 13, fontWeight: 600 }}>
                  {view.employee.name}
                </span>
                <span className="tiny muted">{view.employee.role_title}</span>
              </span>
              <Icon name="chevron" size={13} />
            </button>
            {modal === 'picker' && (
              <div className="picker-menu">
                <div className="picker-group">Demo profiles</div>
                {personas.map((person) => (
                  <button key={person.employee_id}
                    className={`picker-item${person.employee_id === employeeId ? ' is-active' : ''}`}
                    onClick={() => chooseEmployee(person.employee_id)}>
                    <div style={{ fontSize: 13.5, fontWeight: 600 }}>{person.name}</div>
                    <div className="tiny muted">
                      {person.role_title} → {person.target_title ?? 'no goal set'}
                    </div>
                    {person.persona_note && (
                      <div className="tiny" style={{ color: 'var(--brand-dark)', marginTop: 2 }}>
                        {person.persona_note}
                      </div>
                    )}
                  </button>
                ))}
                <div className="picker-group">Everyone else ({others.length})</div>
                {others.slice(0, 24).map((person) => (
                  <button key={person.employee_id}
                    className={`picker-item${person.employee_id === employeeId ? ' is-active' : ''}`}
                    onClick={() => chooseEmployee(person.employee_id)}>
                    <div style={{ fontSize: 13.5 }}>{person.name}</div>
                    <div className="tiny muted">{person.role_title} · {person.location}</div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="main">
        <div className="column">
          <Hero
            view={view}
            onChangeTarget={() => setTab('explore')}
            onExplainLikelihood={() => setModal('likelihood')}
          />

          <div className="tabs" role="tablist">
            {TABS.map((item) => (
              <button key={item.key} role="tab" aria-selected={tab === item.key}
                className={`tab${tab === item.key ? ' is-active' : ''}`}
                onClick={() => setTab(item.key)}>
                {item.label}
              </button>
            ))}
          </div>

          {tab === 'journey' && (
            <>
              <NextBest view={view} onSelect={(id) => {
                const found = view.quest.steps.find((s) => s.id === id);
                if (found) setStep(found);
              }} />
              <QuestMap view={view} selectedStep={step} onSelectStep={setStep} />
            </>
          )}
          {tab === 'skills' && <SkillsPanel view={view} />}
          {tab === 'explore' && (
            <ExplorePanel view={view} busy={busy} onChoose={chooseTarget} />
          )}
          {tab === 'achievements' && (
            <AchievementsPanel view={view} leaderboard={view.leaderboard ?? []} />
          )}
        </div>

        <Assistant
          turns={turns}
          busy={asking}
          mode={assistantMode}
          provider={stats?.assistant_provider ?? null}
          suggestions={suggestions}
          onAsk={ask}
          onShowContext={openContext}
        />
      </main>

      {step && (
        <StepDrawer
          step={step}
          view={view}
          busy={busy}
          onClose={() => setStep(null)}
          onComplete={completeActivity}
          onAsk={(question) => { setStep(null); ask(question); }}
        />
      )}

      {modal === 'likelihood' && (
        <Modal title="Role fit and 12-month likelihood" onClose={() => setModal(null)}>
          <p className="small">
            <strong>Role fit ({view.readiness.percent}%)</strong> is how much of what
            {' '}{view.quest.target.title} asks for you already have: skills against the
            published bar, formal gates, breadth, time in role and performance. It is
            transparent, and it is the number your plan moves.
          </p>
          <p className="small">
            <strong>12-month likelihood ({view.readiness.likelihood_percent}%)</strong>
            {' '}is a trained model's estimate that the move actually happens within a
            year. {view.readiness.likelihood_note}
          </p>
          <p className="small">
            Both are shown because only one of them is in your hands. A strong candidate
            for a scarce role has a high fit and a low likelihood, and being told only
            the second would be misleading.
          </p>
          {view.readiness.drivers.length > 0 && (
            <div>
              <div className="section-label">What the model is reacting to</div>
              <table className="table">
                <thead>
                  <tr><th>Signal</th><th>Who owns it</th><th className="num">Effect</th></tr>
                </thead>
                <tbody>
                  {view.readiness.drivers.map((driver) => (
                    <tr key={driver.feature}>
                      <td>{driver.label}</td>
                      <td className="small muted">{driver.bucket_label}</td>
                      <td className="num" style={{
                        color: driver.direction === 'up' ? 'var(--good)' : 'var(--serious)',
                      }}>
                        {driver.direction === 'up' ? '↑' : '↓'} {Math.abs(driver.contribution).toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Modal>
      )}

      {modal === 'context' && (
        <Modal title="Everything the coach can see" onClose={() => setModal(null)}>
          <p className="small">
            The assistant may only use the text below. It is generated from your own
            record — no other employee's data, and nothing outside this brief.
          </p>
          <pre style={{
            whiteSpace: 'pre-wrap', fontFamily: 'var(--mono)', fontSize: 11.5,
            background: 'var(--surface-2)', border: '1px solid var(--border)',
            borderRadius: 9, padding: 14, margin: 0, maxHeight: '52vh', overflow: 'auto',
          }}>{contextText}</pre>
        </Modal>
      )}

      {modal === 'model' && modelInfo && (
        <Modal title="How Career Quest works" onClose={() => setModal(null)}>
          <p className="small">
            Your plan is assembled from four sources: the skill bar the role publishes,
            the formal gates it cannot be filled without, the experience the
            organisation expects, and the eligibility rules. Nothing in it is a
            suggestion without a reason attached.
          </p>
          {modelInfo.available ? (
            <>
              <div className="stat-grid">
                <div className="stat">
                  <div className="stat-label">Model</div>
                  <div className="stat-value" style={{ fontSize: 15 }}>
                    {modelInfo.trees} trees
                  </div>
                  <div className="stat-note">gradient-boosted decision trees</div>
                </div>
                <div className="stat">
                  <div className="stat-label">Trained on</div>
                  <div className="stat-value">{modelInfo.training?.samples}</div>
                  <div className="stat-note">career snapshots</div>
                </div>
                <div className="stat">
                  <div className="stat-label">Held-out AUC</div>
                  <div className="stat-value">
                    {modelInfo.metrics?.holdout_people?.roc_auc?.toFixed(3)}
                  </div>
                  <div className="stat-note">
                    baseline {modelInfo.metrics?.holdout_people_baseline?.roc_auc?.toFixed(3)}
                  </div>
                </div>
                <div className="stat">
                  <div className="stat-label">Unseen organisation</div>
                  <div className="stat-value">
                    {modelInfo.metrics?.unseen_organisation?.roc_auc?.toFixed(3)}
                  </div>
                  <div className="stat-note">a second simulated bank</div>
                </div>
              </div>
              <div>
                <div className="section-label">What the model leans on</div>
                <div className="bars">
                  {(modelInfo.importance ?? []).map((row: any) => (
                    <div className="bar-row" key={row.feature}>
                      <span>{row.label}</span>
                      <span className="bar-track">
                        <span className="bar-fill" style={{
                          width: `${(row.importance / modelInfo.importance[0].importance) * 100}%`,
                        }} />
                      </span>
                      <span className="bar-value">{(row.importance * 100).toFixed(1)}%</span>
                    </div>
                  ))}
                </div>
              </div>
              <p className="tiny muted">{modelInfo.metrics?.note}</p>
            </>
          ) : (
            <p className="small">
              No trained model is loaded, so readiness uses the transparent weighted
              score. Run <span className="mono">python scripts/train_readiness.py</span> to
              train one.
            </p>
          )}
        </Modal>
      )}

      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className={`toast${t.celebrate ? ' celebrate' : ''}`}>
            {t.celebrate && <Icon name="spark" size={15} />}{t.text}
          </div>
        ))}
      </div>
    </div>
  );
}
