import { FormEvent, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  LoaderCircle,
  Play,
  Sparkles,
  Globe,
  FileText,
  ShieldCheck,
  ClipboardList,
} from 'lucide-react';
import { api, Brief, Campaign, Workspace } from './core';
import { Channel, ErrorLine } from './shared';

const empty: Brief = {
  company: '',
  website: '',
  market: '',
  industry: '',
  goal: '',
  products: '',
  voice: 'Practical and trustworthy',
  channels: ['LinkedIn', 'Google Search', 'SEO', 'WhatsApp'],
  policies: ['DPDP', 'GDPR', 'CAN-SPAM'],
};
const voices = [
  'Practical and trustworthy',
  'Friendly and conversational',
  'Bold and energetic',
  'Professional and expert',
];
const fields = [
  ['company', 'Company name', 'e.g. Kovai Flowtech Pumps'],
  ['website', 'Website', 'company.com'],
  ['industry', 'Industry', 'e.g. Pump manufacturing'],
  ['market', 'Target market', 'Cities, states or countries'],
] as const;

export function BriefForm({
  data,
  back,
  created,
  initial,
}: {
  data: Workspace;
  back: () => void;
  created: (r: Campaign) => void;
  initial?: Brief;
}) {
  const [b, set] = useState<Brief>(initial || empty);
  const [live, mode] = useState(false);
  const [error, fail] = useState('');
  const [busy, wait] = useState(false);
  function toggle(k: 'channels' | 'policies', s: string) {
    set({ ...b, [k]: b[k].includes(s) ? b[k].filter((c) => c !== s) : [...b[k], s] });
  }
  async function start(sample = false) {
    fail('');
    wait(true);
    try {
      if (!sample && (!b.channels.length || !b.policies.length))
        throw Error('Select at least one channel and one policy.');
      const r = await api<Campaign>(
        sample ? '/sample' : '/runs',
        sample ? {} : { brief: b, mode: live ? 'live' : 'local' },
      );
      created(r);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    void start();
  }
  return (
    <div className="narrow">
      <button className="link" onClick={back}>
        <ArrowLeft /> Back
      </button>
      <div className="row between wrap pagehead">
        <div>
          <h1>{initial ? 'Reuse campaign brief' : 'New campaign'}</h1>
          <p>Tell the agent who you serve and what you want to achieve.</p>
        </div>
        <button disabled={busy} onClick={() => start(true)}>
          <Play />
          Show sample run
        </button>
      </div>
      <form className="card form" onSubmit={submit}>
        <h2>
          <ClipboardList />
          Company brief
        </h2>
        <div className="grid2">
          {fields.map(([k, label, placeholder]) => (
            <label key={k}>
              {label}
              <input
                name={k}
                required
                maxLength={240}
                value={b[k]}
                placeholder={placeholder}
                onChange={(e) => set({ ...b, [k]: e.target.value })}
              />
            </label>
          ))}
        </div>
        <label>
          Products or services <small>Optional</small>
          <input
            maxLength={600}
            value={b.products}
            placeholder="What should this campaign promote?"
            onChange={(e) => set({ ...b, products: e.target.value })}
          />
        </label>
        <label>
          Goal or known pain point <small>Optional</small>
          <textarea
            maxLength={1400}
            rows={3}
            value={b.goal}
            placeholder="e.g. Grow the dealer network and increase direct enquiries."
            onChange={(e) => set({ ...b, goal: e.target.value })}
          />
        </label>
        <fieldset>
          <legend>Approved channels</legend>
          <div className="row wrap">
            {data.channels.map((c) => (
              <button
                type="button"
                className="choice"
                aria-pressed={b.channels.includes(c)}
                onClick={() => toggle('channels', c)}
                key={c}
              >
                <Channel name={c} />
                {c}
                {b.channels.includes(c) && <Check size={14} />}
              </button>
            ))}
          </div>
        </fieldset>
        <label>
          Brand voice
          <select value={b.voice} onChange={(e) => set({ ...b, voice: e.target.value })}>
            {voices.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <fieldset>
          <legend>Outreach policies</legend>
          <div className="row wrap">
            {empty.policies.map((p) => (
              <label key={p} className="checkbox">
                <input
                  type="checkbox"
                  checked={b.policies.includes(p)}
                  onChange={() => toggle('policies', p)}
                />
                {p}
              </label>
            ))}
          </div>
          <p>Every direct handoff requires consent, a verified destination and a fresh opt-out check.</p>
        </fieldset>
        <hr />
        <h2>
          <Sparkles />
          Run mode
        </h2>
        <div className="grid2">
          <button type="button" className="mode" aria-pressed={!live} onClick={() => mode(false)}>
            <FileText />
            <div>
              Brief only<p>Build a local plan from your inputs. No web research.</p>
            </div>
          </button>
          <button
            type="button"
            className="mode"
            aria-pressed={live}
            disabled={!data.live}
            onClick={() => mode(true)}
          >
            <Globe />
            <div>
              Claude research
              <p>
                {data.live
                  ? 'Send your brief to Claude for web research. API charges apply.'
                  : 'Set ANTHROPIC_API_KEY in backend/.env to enable.'}
              </p>
            </div>
          </button>
        </div>
        <ErrorLine error={error} />
        <div className="row between wrap">
          <span className="hint">
            <ShieldCheck />
            All outputs wait for review.
          </span>
          <button className="primary" disabled={busy}>
            {busy ? <LoaderCircle className="spin" /> : <Sparkles />}Run agent
            <ArrowRight />
          </button>
        </div>
      </form>
      <details className="muted">
        <summary>
          What the agent does <ChevronDown />
        </summary>
        Discover the company, diagnose barriers to growth, map contacts, plan 30 days of activity and
        draft channel content.
      </details>
    </div>
  );
}
