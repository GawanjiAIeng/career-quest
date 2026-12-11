import type { ReactNode } from 'react';

/* ----------------------------------------------------------------- icons */

const PATHS: Record<string, ReactNode> = {
  check: <polyline points="3,8 6.5,12 13,3.5" />,
  lock: <>
    <rect x="4" y="9" width="12" height="9" rx="2" />
    <path d="M7 9V6.5a3 3 0 0 1 6 0V9" />
  </>,
  spark: <path d="M10 2.5 11.8 8l5.5 1.8-5.5 1.8L10 17l-1.8-5.4L2.7 9.8 8.2 8z" />,
  seal: <>
    <circle cx="10" cy="8" r="5" />
    <path d="M7 12.5 6 18l4-2 4 2-1-5.5" />
  </>,
  key: <>
    <circle cx="7" cy="7" r="3.5" />
    <path d="m9.6 9.6 6.4 6.4M13 13l2 2M11 11l1.5 1.5" />
  </>,
  crown: <path d="M3 14h14l1-8-4.5 3L10 4 6.5 9 2 6z" />,
  compass: <>
    <circle cx="10" cy="10" r="7.5" />
    <path d="m13 7-2 4-4 2 2-4z" />
  </>,
  link: <>
    <path d="M8.5 11.5a3.5 3.5 0 0 0 5 0l2-2a3.54 3.54 0 0 0-5-5l-1 1" />
    <path d="M11.5 8.5a3.5 3.5 0 0 0-5 0l-2 2a3.54 3.54 0 0 0 5 5l1-1" />
  </>,
  star: <path d="m10 2.8 2.2 4.6 5 .7-3.6 3.5.9 5-4.5-2.4L5.5 16.6l.9-5L2.8 8.1l5-.7z" />,
  orbit: <>
    <circle cx="10" cy="10" r="3" />
    <ellipse cx="10" cy="10" rx="8" ry="4" transform="rotate(-30 10 10)" />
  </>,
  flag: <path d="M5 18V3h9l-1.5 3L14 9H5" />,
  trophy: <>
    <path d="M6 3h8v4a4 4 0 0 1-8 0z" />
    <path d="M6 4H3.5v1A3.5 3.5 0 0 0 6 8M14 4h2.5v1A3.5 3.5 0 0 1 14 8" />
    <path d="M10 11v3M7 17h6" />
  </>,
  pulse: <path d="M2 10h3.5L8 4.5 12 15l2.2-5H18" />,
  podium: <>
    <rect x="7.5" y="5" width="5" height="12" />
    <rect x="2" y="9" width="5" height="8" />
    <rect x="13" y="11" width="5" height="6" />
  </>,
  globe: <>
    <circle cx="10" cy="10" r="7.5" />
    <path d="M2.5 10h15M10 2.5c2 2.4 3 4.9 3 7.5s-1 5.1-3 7.5c-2-2.4-3-4.9-3-7.5s1-5.1 3-7.5z" />
  </>,
  blocks: <>
    <rect x="3" y="3" width="6" height="6" rx="1" />
    <rect x="11" y="3" width="6" height="6" rx="1" />
    <rect x="3" y="11" width="6" height="6" rx="1" />
    <rect x="11" y="11" width="6" height="6" rx="1" />
  </>,
  course: <path d="M3 5.5 10 3l7 2.5L10 8zM3 5.5V13c0 1.5 3 3 7 3s7-1.5 7-3V5.5" />,
  assessment: <>
    <rect x="4" y="2.5" width="12" height="15" rx="2" />
    <path d="M7 7h6M7 10.5h6M7 14h3" />
  </>,
  rotation: <>
    <path d="M16 10a6 6 0 1 1-2-4.5" />
    <polyline points="16,2.5 16,6 12.5,6" />
  </>,
  mentorship: <>
    <circle cx="7" cy="7" r="2.8" />
    <path d="M2.5 17c0-2.8 2-4.5 4.5-4.5s4.5 1.7 4.5 4.5" />
    <circle cx="14.5" cy="8.5" r="2.2" />
    <path d="M13 13c2.3 0 4.5 1.3 4.5 4" />
  </>,
  certification: <>
    <circle cx="10" cy="8" r="5" />
    <path d="m7 12.5-1 5.5 4-2 4 2-1-5.5" />
  </>,
  project: <>
    <path d="M3 6a2 2 0 0 1 2-2h3l1.5 2H15a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
  </>,
  move: <>
    <path d="M3 10h11" />
    <polyline points="11,6.5 14.5,10 11,13.5" />
  </>,
  target: <>
    <circle cx="10" cy="10" r="7.5" />
    <circle cx="10" cy="10" r="3.5" />
  </>,
  send: <path d="M3 10 17 3l-5 14-2.5-5.5z" />,
  close: <path d="m5 5 10 10M15 5 5 15" />,
  chevron: <polyline points="7,4 13,10 7,16" />,
  info: <>
    <circle cx="10" cy="10" r="7.5" />
    <path d="M10 9v5M10 6.2v.1" />
  </>,
};

export function Icon({ name, size = 16 }: { name: string; size?: number }) {
  const path = PATHS[name] ?? PATHS.info;
  return (
    <svg viewBox="0 0 20 20" width={size} height={size} aria-hidden="true"
      style={{ fill: 'none', stroke: 'currentColor', strokeWidth: 1.7,
        strokeLinecap: 'round', strokeLinejoin: 'round', display: 'block' }}>
      {path}
    </svg>
  );
}

/* ------------------------------------------------------------ ring gauge */

export function RingGauge({
  value, size = 128, stroke = 11, label, caption, colour = 'var(--brand)',
}: {
  value: number; size?: number; stroke?: number;
  label: string; caption?: string; colour?: string;
}) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, value));
  const offset = circumference * (1 - clamped / 100);
  return (
    <div className="ring-wrap">
      <div className="ring" style={{ width: size, height: size }}>
        <svg width={size} height={size} role="img"
          aria-label={`${label}: ${clamped.toFixed(0)} percent`}>
          <circle cx={size / 2} cy={size / 2} r={radius} fill="none"
            stroke="var(--surface-3)" strokeWidth={stroke} />
          <circle cx={size / 2} cy={size / 2} r={radius} fill="none"
            stroke={colour} strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={circumference} strokeDashoffset={offset}
            transform={`rotate(-90 ${size / 2} ${size / 2})`}
            style={{ transition: 'stroke-dashoffset .5s ease' }} />
        </svg>
        <div className="ring-centre">
          <div className="ring-value">{clamped.toFixed(0)}<span style={{ fontSize: 14 }}>%</span></div>
          <div className="ring-label">{label}</div>
        </div>
      </div>
      {caption && <div className="tiny muted" style={{ maxWidth: size + 60, textAlign: 'center' }}>{caption}</div>}
    </div>
  );
}

/* ------------------------------------------------------------- progress */

export function Progress({ value, slim = false, colour }: {
  value: number; slim?: boolean; colour?: string;
}) {
  return (
    <div className={`progress${slim ? ' slim' : ''}`}>
      <span style={{ width: `${Math.max(0, Math.min(100, value * 100))}%`, background: colour }} />
    </div>
  );
}

/* ---------------------------------------------------------------- modal */

export function Modal({ title, onClose, children }: {
  title: string; onClose: () => void; children: ReactNode;
}) {
  return (
    <div className="modal-backdrop" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            <Icon name="close" size={18} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- helpers */

export const BAND_CHIP: Record<string, string> = {
  ready: 'chip-good', nearly: 'chip-brand', building: 'chip-warning', early: 'chip-serious',
};

export function initials(name: string): string {
  return name.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase();
}

export function months(value: number): string {
  if (value < 1) return 'under a month';
  if (value < 12) return `${Math.round(value)} month${Math.round(value) === 1 ? '' : 's'}`;
  const years = value / 12;
  return `${years.toFixed(years < 3 ? 1 : 0)} years`;
}

export function weeksLabel(value: number): string {
  if (!value) return '—';
  if (value < 9) return `${value} week${value === 1 ? '' : 's'}`;
  return `${Math.round(value / 4.3)} months`;
}

export const TYPE_ICON: Record<string, string> = {
  course: 'course', assessment: 'assessment', rotation: 'rotation',
  mentorship: 'mentorship', certification: 'certification', project: 'project',
  move: 'move',
};
