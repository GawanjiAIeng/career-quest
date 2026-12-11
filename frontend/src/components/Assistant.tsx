import { useEffect, useRef, useState } from 'react';
import type { ChatTurn } from '../types';
import { Icon } from './ui';

export function Assistant({
  turns, busy, mode, provider, suggestions, onAsk, onShowContext,
}: {
  turns: ChatTurn[];
  busy: boolean;
  mode: 'llm' | 'grounded';
  provider: string | null;
  suggestions: string[];
  onAsk: (question: string) => void;
  onShowContext: () => void;
}) {
  const [draft, setDraft] = useState('');
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight, behavior: 'smooth' });
  }, [turns, busy]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const question = draft.trim();
    if (!question || busy) return;
    setDraft('');
    onAsk(question);
  };

  return (
    <aside className="card assistant">
      <div className="assistant-head">
        <span className="assistant-dot" />
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: 14, fontWeight: 640 }}>Career coach</div>
          <div className="tiny muted">
            {mode === 'llm'
              ? `grounded answers via ${provider}`
              : 'grounded answers, running locally'}
          </div>
        </div>
        <button className="btn btn-sm btn-ghost" onClick={onShowContext}
          title="See exactly what the assistant is allowed to use">
          <Icon name="info" size={14} />
        </button>
      </div>

      <div className="assistant-body" ref={bodyRef}>
        {turns.map((turn, index) => (
          <div key={index} className={`bubble ${turn.role}`}>
            {turn.content}
            {turn.role === 'assistant' && turn.mode === 'grounded' && index > 0 && (
              <div className="bubble-meta">built from your quest, gaps and peer data</div>
            )}
          </div>
        ))}
        {busy && (
          <div className="bubble assistant">
            <span className="typing"><i /><i /><i /></span>
          </div>
        )}
      </div>

      {!busy && suggestions.length > 0 && (
        <div className="assistant-suggestions">
          {suggestions.slice(0, 3).map((suggestion) => (
            <button key={suggestion} className="suggestion" onClick={() => onAsk(suggestion)}>
              {suggestion}
            </button>
          ))}
        </div>
      )}

      <form className="assistant-form" onSubmit={submit}>
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Ask about your career…"
          aria-label="Ask the career coach"
        />
        <button className="btn btn-primary btn-sm" type="submit" disabled={busy || !draft.trim()}
          aria-label="Send">
          <Icon name="send" size={15} />
        </button>
      </form>
    </aside>
  );
}
