export type Brief = {
  company: string;
  website: string;
  industry: string;
  market: string;
  goal: string;
  products: string;
  channels: string[];
  voice: string;
  policies: string[];
};
export type Draft = { channel: string; title: string; body: string };
export type Review = {
  decision: 'approved' | 'pending' | 'changes';
  reviewer?: string;
  note?: string;
  time?: string;
};
export type Summary = {
  id: string;
  created: string;
  mode: 'sample' | 'local' | 'live';
  status: 'ready' | 'running' | 'failed';
  brief: Brief;
  reviews: Record<string, Review>;
};
export type EvidenceStatus = 'sourced_fact' | 'assumption' | 'unknown';
export type ResearchCategory =
  | 'company'
  | 'competitor'
  | 'customer_pain_point'
  | 'buying_trigger'
  | 'objection'
  | 'customer_language'
  | 'marketing_strategy';
export type ResearchFinding = {
  category: ResearchCategory;
  subject: string;
  statement: string;
  evidence_status: EvidenceStatus;
  sources: number[];
  confidence?: 'High' | 'Medium' | 'Low' | null;
};
export type StrategyRecommendation = {
  statement: string;
  rationale: string;
  evidence_status: 'assumption';
  finding_refs: number[];
};
export type MarketingStrategy = {
  segment_priorities: StrategyRecommendation[];
  positioning: StrategyRecommendation[];
  value_propositions: StrategyRecommendation[];
  messaging_themes: StrategyRecommendation[];
  pain_point_mapping: StrategyRecommendation[];
  competitive_positioning: StrategyRecommendation[];
  content_pillars: StrategyRecommendation[];
  campaign_angles: StrategyRecommendation[];
  calls_to_action: StrategyRecommendation[];
  priorities: StrategyRecommendation[];
};
export type Report = {
  schema_version?: number;
  summary: string;
  audience: string;
  research_findings?: ResearchFinding[];
  marketing_strategy?: MarketingStrategy;
  quality_warnings?: { code: string; detail: string }[];
  budget: string;
  keywords: string[];
  issues: { title: string; impact: string; evidence: string; action: string; sources: number[] }[];
  contacts: {
    role: string;
    name: string;
    reason: string;
    reach: string;
    confidence: string;
    sources: number[];
  }[];
  weeks: { title: string; tasks: string[] }[];
  metrics: { label: string; baseline: string; target: string }[];
  drafts: Draft[];
};
export type Campaign = Summary & {
  step: number;
  error: string;
  version: number;
  report: Report;
  sources: { title: string; url: string; excerpt: string }[];
  events: { time: string; item: string; action: string; reviewer?: string; note?: string }[];
  recipients: {
    id: string;
    name: string;
    address: string;
    channel: string;
    consent_date: string;
    source: string;
  }[];
};
export type Workspace = { runs: Summary[]; live: boolean; channels: string[] };
export type UserSession = {
  id: string;
  email: string;
  workspaces: { id: string; name: string; role: 'owner' | 'member' }[];
  active_workspace_id: string;
  active_role: 'owner' | 'member';
};
export type Notice = (s: string) => void;
export type Commit = (run: Campaign, message?: string) => void;
export const modes = { sample: 'Sample run', local: 'Brief only', live: 'Claude research' };
export const statuses = { approved: 'Approved', changes: 'Changes requested', pending: 'Needs review' };
export const date = (s: string) =>
  new Date(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
export const initials = (s: string) =>
  s
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => x[0])
    .join('')
    .toUpperCase();
export const endpoint = (r: Campaign, path: string) => '/runs/' + r.id + '/' + path;
export const count = (r: Summary) =>
  Object.values(r.reviews).filter((x) => x.decision !== 'approved').length;

export async function api<T>(path: string, body?: unknown, method = body ? 'POST' : 'GET'): Promise<T> {
  const csrf = document.cookie
    .split('; ')
    .find((item) => item.startsWith('adople_csrf='))
    ?.slice('adople_csrf='.length);
  const unsafe = !['GET', 'HEAD', 'OPTIONS'].includes(method.toUpperCase());
  const res = await fetch('/api' + path, {
    method,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(unsafe && csrf ? { 'X-CSRF-Token': decodeURIComponent(csrf) } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401) {
    window.dispatchEvent(new Event('locked'));
    throw Error('Sign in to continue. Your session may have expired.');
  }
  if (!res.ok) {
    const e = (await res.json().catch(() => ({}))).detail;
    if (res.status === 401) window.dispatchEvent(new Event('locked'));
    throw Error(
      Array.isArray(e)
        ? e.map((x) => x.loc.slice(1).join(' ') + ' ' + x.msg).join('. ')
        : e || 'Request failed. Check that FastAPI is running.',
    );
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}
export function download(name: string, text: string, type: string) {
  const a = document.createElement('a');
  const url = URL.createObjectURL(new Blob([text], { type }));
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function copy(text: string, notify: Notice) {
  try {
    await navigator.clipboard.writeText(text);
    notify('Copied to clipboard');
  } catch {
    notify('Clipboard unavailable. Select the text and copy manually.');
  }
}
