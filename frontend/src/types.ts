/* Shapes returned by the API. Loose where the payload is deep, strict where
   the UI relies on a field. */

export type Band = 'ready' | 'nearly' | 'building' | 'early';
export type StepStatus = 'done' | 'available' | 'locked' | 'pending';

export interface DirectoryEntry {
  employee_id: string;
  name: string;
  role_title: string;
  grade: number;
  family_label: string;
  location: string;
  target_role_id: string | null;
  target_title: string | null;
  xp: number;
  is_persona: boolean;
  persona_note: string | null;
}

export interface SkillRow {
  skill_id: string;
  skill: string;
  category?: string;
  required?: number | null;
  current?: number;
  level?: number;
  level_label?: string;
  gap: number;
}

export interface QuestStep {
  id: string;
  kind: 'activity' | 'milestone';
  stage: string;
  title: string;
  status: StepStatus;
  why: string;
  xp: number;
  weeks: number;
  hours: number;
  type?: string;
  type_label?: string;
  provider?: string;
  summary?: string;
  detail?: string;
  is_gate?: boolean;
  blocked_by?: { id: string; title: string }[];
  skills?: { skill_id: string; skill: string; gain: number; closes_gap: number }[];
  peer_share?: number | null;
  peer_sample?: number;
}

export interface QuestStage {
  key: string;
  title: string;
  description: string;
  status: 'complete' | 'active' | 'upcoming';
  steps: QuestStep[];
  done: number;
  total: number;
  progress: number;
  xp: number;
  weeks: number;
}

export interface Quest {
  target: {
    role_id: string;
    title: string;
    family: string;
    family_label: string;
    grade: number;
    summary: string;
    openings: number;
  };
  stages: QuestStage[];
  steps: QuestStep[];
  eligibility: {
    checks: { key: string; label: string; met: boolean; detail: string; shortfall_months?: number }[];
    met: number;
    total: number;
    eligible: boolean;
  };
  gaps: { rows: SkillRow[]; coverage: number; gap_total: number; gap_count: number };
  totals: {
    steps: number; done: number; remaining: number; progress: number;
    weeks_remaining: number; hours_remaining: number; xp_available: number;
  };
  peers: PeerSummary;
}

export interface PeerSummary {
  sample: number;
  reliable: boolean;
  typical_months_in_prior_role: number | null;
  typical_performance: number | null;
  common_prior_roles: { role_id: string; title: string; share: number; count: number;
    median_months_before_move: number | null }[];
  common_activities: { activity_id: string; title: string; type: string; share: number }[];
}

export interface Driver {
  feature: string;
  label: string;
  value: number;
  contribution: number;
  direction: 'up' | 'down';
  bucket: 'you' | 'manager' | 'role';
  bucket_label: string;
  actionable: boolean;
}

export interface Readiness {
  percent: number;
  band: Band;
  band_label: string;
  fit: number;
  likelihood_percent: number;
  likelihood: number;
  model_used: boolean;
  openings_per_year: number;
  likelihood_note: string;
  drivers: Driver[];
  drivers_by_bucket: Record<string, Driver[]>;
  competition?: {
    available: boolean;
    candidates: number;
    rank?: number;
    percentile?: number;
    feeder_roles?: string[];
  };
}

export interface NextAction {
  activity_id: string;
  title: string;
  type: string;
  type_label: string;
  weeks: number;
  hours: number;
  xp: number;
  before: number;
  after: number;
  delta: number;
  likelihood_before: number;
  likelihood_after: number;
  likelihood_delta: number;
  delta_per_week: number;
}

export interface Badge {
  id: string; title: string; description: string;
  tier: 'bronze' | 'silver' | 'gold';
  icon: string; earned: boolean; detail: string; xp: number;
}

export interface Progression {
  xp: { total: number; from_activities: number; from_badges: number;
    from_stages: number; from_streak: number };
  level: number;
  level_title: string;
  level_progress: number;
  xp_into_level: number;
  xp_for_next_level: number;
  next_level_title: string | null;
  streak_months: number;
  badges: Badge[];
  badges_earned: number;
  badges_total: number;
  cohort: {
    available: boolean; grade?: number; peer_count?: number;
    xp_percentile?: number; activity_percentile?: number;
    median_peer_xp?: number; median_peer_activities?: number;
  };
  levels: { level: number; xp: number; title: string }[];
}

export interface Alternative {
  role_id: string; title: string; grade: number; family: string; family_label: string;
  summary: string; openings: number; steps: number;
  readiness: number; readiness_percent: number; band: Band;
  coverage: number; gap_count: number; gap_total: number;
  same_family: boolean; peer_sample: number;
}

export interface Route {
  path: string[];
  roles: { role_id: string; title: string; grade: number; family: string }[];
  steps: number;
  months: number;
  likelihood: number;
  edges: { from_role: string; to_role: string; typical_months: number; observed_moves: number }[];
}

export interface EmployeeView {
  employee: {
    employee_id: string; name: string; role_id: string; role_title: string;
    family: string; family_label: string; grade: number; department: string;
    location: string; performance: number; performance_history: number[];
    months_in_role: number; tenure_months: number; target_role_id: string | null;
    skills: Record<string, number>;
  };
  manager: { name: string; role_title: string } | null;
  quest: Quest;
  readiness: Readiness;
  projection: { months: number; now: number; if_nothing_changes: number; delta: number };
  next_actions: NextAction[];
  next_actions_basis: { metric: string; note: string };
  progression: Progression;
  alternatives: Alternative[];
  route: Route | null;
  feed: {
    activity_id: string | null; title: string; type: string; type_label: string;
    completed_on: string; months_ago: number; xp: number; score: number | null;
    skills: string[];
  }[];
  skills: {
    categories: { key: string; label: string; skills: SkillRow[] }[];
    levels: Record<string, string>;
  };
  leaderboard: {
    rank: number; label: string; is_you: boolean; xp: number;
    activities: number; role_title: string | null;
  }[];
  today: string;
  model_available: boolean;
}

export interface AssistantReply {
  answer: string;
  mode: 'llm' | 'grounded';
  provider: string | null;
  model: string | null;
  intent: string;
  refers_to: string | null;
  suggestions: string[];
  note?: string | null;
  grounded_in: string;
}

export interface ChatTurn {
  role: 'user' | 'assistant';
  content: string;
  mode?: 'llm' | 'grounded';
}
