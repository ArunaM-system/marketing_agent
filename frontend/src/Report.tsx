import { FormEvent, useState } from 'react';
import {
  Activity,
  ArrowRight,
  BriefcaseBusiness,
  CalendarDays,
  Check,
  CheckCheck,
  ChevronDown,
  ClipboardCheck,
  Copy,
  FilePenLine,
  Lightbulb,
  MapPin,
  NotebookPen,
  PanelsTopLeft,
  Pencil,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Target,
  Users,
  Wallet,
  TriangleAlert,
} from 'lucide-react';
import {
  api,
  Campaign,
  Commit,
  copy,
  date,
  Draft,
  endpoint,
  MarketingStrategy,
  modes,
  Notice,
  ResearchFinding,
  Review,
  StrategyRecommendation,
} from './core';
import { Art, Channel, ErrorLine, Modal, Status } from './shared';
import { Handoff, Optout, Recipients } from './Outreach';

export const tabs = ['Overview', 'Decision-makers', '30-day plan', 'Drafts'];
const icons = [PanelsTopLeft, Users, CalendarDays, FilePenLine];
const stages = ['Discover', 'Diagnose', 'Map contacts', 'Plan', 'Draft'];
type Props = {
  r: Campaign;
  tab: number;
  select: (n: number) => void;
  commit: Commit;
  notify: Notice;
  optouts: Optout[];
  reuse: () => void;
};
function Links({ r, refs }: { r: Campaign; refs: number[] }) {
  return (
    <>
      {refs.map((i) => (
        r.sources[i - 1] ? (
          <a
            key={i}
            className="ref"
            href={r.sources[i - 1].url}
            target="_blank"
            rel="noreferrer"
            title={r.sources[i - 1].title}
          >
            [{i}]
          </a>
        ) : (
          <span key={i} className="ref missing-ref" title="This source is unavailable in the saved report">
            [{i} unavailable]
          </span>
        )
      ))}
    </>
  );
}
const evidenceLabel = {
  sourced_fact: 'Sourced fact',
  assumption: 'Assumption · validate',
  unknown: 'Unknown · evidence unavailable',
};
const categoryLabels: Record<ResearchFinding['category'], string> = {
  company: 'Company overview',
  competitor: 'Competitor analysis',
  customer_pain_point: 'Customer pain point',
  buying_trigger: 'Buying trigger',
  objection: 'Customer objection',
  customer_language: 'Customer language and needs',
  marketing_strategy: 'Strategy insight',
};
const strategySections: [keyof MarketingStrategy, string][] = [
  ['segment_priorities', 'Target audience and segment priorities'],
  ['positioning', 'Positioning and differentiation'],
  ['value_propositions', 'Core value propositions'],
  ['messaging_themes', 'Messaging themes'],
  ['pain_point_mapping', 'Pain-point-to-solution mapping'],
  ['competitive_positioning', 'Competitive positioning'],
  ['content_pillars', 'Content pillars'],
  ['campaign_angles', 'Recommended campaign angles'],
  ['calls_to_action', 'Suggested calls to action'],
  ['priorities', 'Marketing priorities and rationale'],
];
function EvidenceTag({ status }: { status: ResearchFinding['evidence_status'] }) {
  return <span className={'tag evidence-' + status}>{evidenceLabel[status]}</span>;
}
function Findings({ r, findings }: { r: Campaign; findings: { finding: ResearchFinding; index: number }[] }) {
  const visible = findings.filter(({ finding }) => ['company', 'competitor'].includes(finding.category));
  return (
    <section className="section" aria-labelledby="company-research-heading">
      <div className="row between section wrap">
        <h2 id="company-research-heading">Company overview and competitor analysis</h2>
        <small>Research contract v{r.report.schema_version ?? 'legacy'} · Up to 3 competitors</small>
      </div>
      {!visible.length ? (
        <p className="card empty">No company or competitor research is available in this report.</p>
      ) : (
        <div className="card issues">
          {visible.map(({ finding, index }) => (
            <FindingCard key={index} r={r} finding={finding} findingIndex={index + 1} />
          ))}
        </div>
      )}
    </section>
  );
}
function FindingCard({ r, finding, findingIndex }: { r: Campaign; finding: ResearchFinding; findingIndex: number }) {
  return (
    <div className="source" id={'finding-' + findingIndex}>
      <div className="row between wrap">
        <b>{finding.subject}</b>
        <div className="row wrap">
          <span className="tag neutral">{categoryLabels[finding.category]}</span>
          <EvidenceTag status={finding.evidence_status} />
          {finding.confidence && <span className="tag neutral">{finding.confidence} confidence</span>}
        </div>
      </div>
      <p>{finding.statement} <Links r={r} refs={finding.sources || []} /></p>
    </div>
  );
}
function CustomerInsights({ r, findings }: { r: Campaign; findings: ResearchFinding[] }) {
  const insights = findings.map((finding, index) => ({ finding, index }))
    .filter(({ finding }) => [
      'customer_pain_point',
      'buying_trigger',
      'objection',
      'customer_language',
    ].includes(finding.category));
  const groups = [
    ['customer_pain_point', 'Pain points'],
    ['buying_trigger', 'Buying triggers and motivations'],
    ['objection', 'Objections and barriers'],
    ['customer_language', 'Customer language and needs'],
  ] as const;
  return (
    <section className="section" aria-labelledby="customer-insights-heading">
      <h2 id="customer-insights-heading">Customer insights</h2>
      <p>Evidence is directional, not statistically representative. Assumptions are hypotheses, not verified customer research.</p>
      {!insights.length ? (
        <p className="card empty">No customer research is available. Legacy reports may not include customer insights.</p>
      ) : (
        groups.map(([category, title]) => {
          const items = insights.filter(({ finding }) => finding.category === category);
          return (
            <div className="insight-group" key={category}>
              <h3>{title}</h3>
              {!items.length ? <p className="muted">No evidence available in this category.</p> : (
                <div className="card issues">
                  {items.map(({ finding, index }) => <FindingCard key={index} r={r} finding={finding} findingIndex={index + 1} />)}
                </div>
              )}
            </div>
          );
        })
      )}
    </section>
  );
}
function Strategy({ r, strategy, findings }: { r: Campaign; strategy?: MarketingStrategy; findings: ResearchFinding[] }) {
  const insights = findings.map((finding, index) => ({ finding, index }))
    .filter(({ finding }) => finding.category === 'marketing_strategy');
  return (
    <section className="section" aria-labelledby="marketing-strategy-heading">
      <h2 id="marketing-strategy-heading">Marketing strategy and recommendations</h2>
      <p>Recommendations are proposals. Review their rationale and linked findings before acting.</p>
      {insights.length > 0 && (
        <div className="insight-group">
          <h3>Strategy insights</h3>
          <div className="card issues">
            {insights.map(({ finding, index }) => (
              <FindingCard key={index} r={r} finding={finding} findingIndex={index + 1} />
            ))}
          </div>
        </div>
      )}
      {!strategy ? (
        <p className="card empty">No strategy synthesis is available in this legacy report.</p>
      ) : (
        <div className="strategy-grid">
          {strategySections.map(([key, title]) => {
            const recommendations = strategy[key] || [];
            return (
              <section className="card strategy-card" key={key}>
                <h3>{title}</h3>
                {!recommendations.length ? <p className="muted">No recommendation available.</p> : recommendations.map((recommendation, i) => (
                  <article className="strategy-recommendation" key={i}>
                    <div className="row between wrap">
                      <EvidenceTag status={recommendation.evidence_status || 'assumption'} />
                      {(recommendation.finding_refs || []).map((reference) => {
                        const finding = findings[reference - 1];
                        return finding ? (
                          <a className="ref" key={reference} href={'#finding-' + reference} title={'Finding: ' + finding.subject}>
                            Finding [{reference}]
                          </a>
                        ) : <span className="ref missing-ref" key={reference}>Finding [{reference} unavailable]</span>;
                      })}
                    </div>
                    <p>{recommendation.statement}</p>
                    <small><b>Rationale:</b> {recommendation.rationale}</small>
                  </article>
                ))}
              </section>
            );
          })}
        </div>
      )}
    </section>
  );
}
function QualityWarnings({ warnings }: { warnings: { code: string; detail: string }[] }) {
  if (!warnings.length) return null;
  return (
    <section className="quality-warning" aria-labelledby="quality-review-heading">
      <h2 id="quality-review-heading">Research quality checks · human review required</h2>
      <p>Automated checks detect structural and lexical issues only. They cannot establish that a cited source semantically proves a claim or that research is representative.</p>
      <ul>{warnings.map((warning, i) => <li key={i}><b>{warning.code.replaceAll('_', ' ')}:</b> {warning.detail}</li>)}</ul>
    </section>
  );
}
function Overview({ r }: { r: Campaign }) {
  const data = r.report;
  const findings = data.research_findings || [];
  return (
    <section>
      <div className="snapshot">
        <div className="heroText">
          <div className="eyebrow">
            <Sparkles size={16} />
            Company snapshot
          </div>
          <p>{data.summary}</p>
          <div className="audience">
            <Users size={17} />
            <div>
              <b>Audience</b> {data.audience}
            </div>
          </div>
        </div>
        <Art />
      </div>
      <Findings r={r} findings={findings.map((finding, index) => ({ finding, index }))} />
      <CustomerInsights r={r} findings={findings} />
      <Strategy r={r} strategy={data.marketing_strategy} findings={findings} />
      <QualityWarnings warnings={data.quality_warnings || []} />
      <div className="row between section wrap">
        <h2>
          Growth pain points <span className="number">{data.issues.length}</span>
        </h2>
        <small>Ranked by revenue impact</small>
      </div>
      {r.mode === 'local' && (
        <p>Planning hypotheses from your brief. Check each one with your team before acting.</p>
      )}
      <div className="card issues">
        {data.issues.map((item, i) => (
          <details key={i} open={i === 0}>
            <summary>
              <span className="rank">{String(i + 1).padStart(2, '0')}</span>
              <b>{item.title}</b>
              <span className={'tag ' + item.impact}>
                <i />
                {item.impact} impact
              </span>
              <ChevronDown size={17} />
            </summary>
            <div className="evidence">
              <p>
                {item.evidence} <Links r={r} refs={item.sources} />
              </p>
              <div className="action">
                <Lightbulb />
                <div>
                  <b>Recommended action</b> {item.action}
                </div>
              </div>
            </div>
          </details>
        ))}
      </div>
      <h2 className="section">Sources and evidence</h2>
      {!r.sources.length ? <p className="card empty">No external sources were used. This report is based on the brief and proposals only.</p> : (
        <div className="card">
          {r.sources.map((s, i) => (
            <div key={i} className="source">
              <a href={s.url} target="_blank" rel="noreferrer">[{i + 1}] {s.title} ↗</a>
              <p>{s.excerpt || 'No supporting excerpt was retained.'}</p>
            </div>
          ))}
        </div>
      )}
      <h2 className="section">Campaign settings</h2>
      <div className="card facts">
        {[
          ['Website', r.brief.website],
          ['Products', r.brief.products || 'Not specified'],
          ['Goal', r.brief.goal || 'Not specified'],
          ['Channels', r.brief.channels.join(', ')],
          ['Brand voice', r.brief.voice],
          ['Policies', r.brief.policies.join(', ')],
        ].map(([name, value]) => (
          <div key={name}>
            <small>{name}</small>
            <p>{value}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
function Contacts({ r, commit, optouts }: Pick<Props, 'r' | 'commit' | 'optouts'>) {
  return (
    <section>
      <h2>Who to talk to</h2>
      <p>
        {r.mode === 'sample'
          ? 'All names, verification labels and channels in this sample are fictional.'
          : 'Verify the source and destination before outreach. A public listing alone does not establish consent.'}
      </p>
      <div className="card contacts">
        <div className="contact header">
          <span>Role</span>
          <span>Name</span>
          <span>Why them</span>
          <span>Where to reach</span>
          <span>Confidence</span>
        </div>
        {r.report.contacts.map((c, i) => (
          <div key={i} className="contact">
            <b>{c.role}</b>
            <span>{c.name}</span>
            <span>{c.reason}</span>
            <span>
              {c.reach} <Links r={r} refs={c.sources} />
            </span>
            <span
              className={
                'tag ' +
                (c.confidence === 'Verified public'
                  ? 'approved'
                  : c.confidence === 'Likely'
                    ? 'pending'
                    : 'neutral')
              }
            >
              {c.confidence}
            </span>
          </div>
        ))}
      </div>
      <div className="print-exclude">
        <Recipients {...{ r, commit, optouts }} />
      </div>
    </section>
  );
}
function ReviewBar({ r, item, review }: { r: Campaign; item: string; review: (i: string) => void }) {
  const v = r.reviews[item];
  return (
    <div className="reviewbar">
      <div>
        <div className="row wrap">
          <Status review={v} />
          {v.reviewer && (
            <small>
              {v.reviewer} · {date(v.time!)}
            </small>
          )}
        </div>
        {v.note && <p>{v.note}</p>}
      </div>
      <button className={v.decision === 'approved' ? '' : 'primary'} onClick={() => review(item)}>
        {v.decision === 'approved' ? <RotateCcw /> : <ClipboardCheck />}
        {v.decision === 'approved' ? 'Reopen review' : item === 'plan' ? 'Review plan' : 'Review draft'}
      </button>
    </div>
  );
}
function Plan({ r, review }: { r: Campaign; review: (i: string) => void }) {
  return (
    <section>
      <div className="row between wrap">
        <h2>30-day campaign plan</h2>
        <small>4 weeks · {r.brief.channels.length} channels</small>
      </div>
      <div className="grid2 weeks">
        {r.report.weeks.map((week, i) => (
          <div className="card week" key={i}>
            <div className="row between">
              <span className="eyebrow">Week {i + 1}</span>
              <small>
                Days {i * 7 + 1}–{i === 3 ? 30 : i * 7 + 7}
              </small>
            </div>
            <h3>{week.title}</h3>
            {week.tasks.map((task, j) => (
              <div className="task" key={j}>
                <span />
                {task}
              </div>
            ))}
          </div>
        ))}
      </div>
      <div className="row between wrap section">
        <h2>Success measures</h2>
        <small>Baseline → Proposed 60-day target</small>
      </div>
      <div className="metrics">
        {r.report.metrics.map((m, i) => (
          <div className="card metric" key={i}>
            <b>{m.label}</b>
            <div className="row wrap">
              <small>{m.baseline}</small>
              <ArrowRight size={15} />
              <strong>{m.target}</strong>
            </div>
          </div>
        ))}
      </div>
      <div className="card section">
        <div id="item-plan" className="budget">
          <Wallet />
          <div>
            <b>Proposed budget</b>
            <p>{r.report.budget}</p>
            <small>
              Approval records sign-off for this plan and its proposed spend. No charges are made.
            </small>
          </div>
        </div>
        <ReviewBar {...{ r, review }} item="plan" />
      </div>
    </section>
  );
}
function DraftCard({
  r,
  d,
  review,
  commit,
  notify,
  select,
}: Pick<Props, 'r' | 'commit' | 'notify' | 'select'> & { d: Draft; review: (i: string) => void }) {
  const [edit, editing] = useState(false);
  const [value, set] = useState(d.body);
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  const [prepare, handoff] = useState(false);
  const direct = ['Email', 'WhatsApp'].includes(d.channel);
  const ready = r.reviews.plan.decision === 'approved' && r.reviews[d.channel].decision === 'approved';
  const hasRecipient = r.recipients.some((p) => p.channel === d.channel);
  async function save() {
    wait(true);
    fail('');
    try {
      commit(
        await api<Campaign>(
          endpoint(r, 'drafts/' + encodeURIComponent(d.channel)),
          { version: r.version, body: value },
          'PATCH',
        ),
        'Draft saved',
      );
      editing(false);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <article className="card draft" id={'item-' + d.channel}>
      <div className="row between wrap">
        <h3>
          <Channel name={d.channel} />
          {d.title}
        </h3>
        {!edit && (
          <div className="row">
            <button
              className="small"
              onClick={() => {
                set(d.body);
                editing(true);
              }}
            >
              <Pencil />
              Edit
            </button>
            <button
              className="small"
              onClick={() =>
                copy((ready && !direct ? '' : '[REVIEW COPY · DO NOT SEND]\n\n') + d.body, notify)
              }
            >
              <Copy />
              {ready && !direct ? 'Copy' : 'Copy draft'}
            </button>
          </div>
        )}
      </div>
      {edit ? (
        <div className="stack">
          <textarea
            aria-label="Draft body"
            rows={10}
            maxLength={8000}
            value={value}
            onChange={(e) => set(e.target.value)}
          />
          <small>Editing this draft resets its approval.</small>
          <ErrorLine error={error} />
          <div className="row end">
            <button onClick={() => editing(false)}>Cancel</button>
            <button className="primary" disabled={busy || !value.trim()} onClick={save}>
              Save draft
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="copybox">{d.body}</div>
          <ReviewBar {...{ r, review }} item={d.channel} />
          {direct && r.mode !== 'sample' && (
            <div className="handoff">
              {!ready ? (
                <small>Approve the plan and this draft to prepare a personal message.</small>
              ) : hasRecipient ? (
                <button onClick={() => handoff(true)}>
                  <ShieldCheck />
                  Prepare handoff
                </button>
              ) : (
                <button className="link" onClick={() => select(1)}>
                  Add a verified {d.channel} recipient <ArrowRight />
                </button>
              )}
            </div>
          )}
        </>
      )}
      {prepare && (
        <Handoff {...{ r, commit, notify }} channel={d.channel} close={() => handoff(false)} />
      )}
    </article>
  );
}
function Decision({
  r,
  item,
  close,
  commit,
}: {
  r: Campaign;
  item: string;
  close: () => void;
  commit: Commit;
}) {
  const reopen = r.reviews[item].decision === 'approved';
  const [decision, set] = useState<Review['decision']>(reopen ? 'pending' : 'approved');
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    fail('');
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const result = await api<Campaign>(endpoint(r, 'reviews/' + encodeURIComponent(item)), {
        ...fields,
        version: r.version,
        decision,
      });
      sessionStorage.setItem('reviewer', String(fields.reviewer));
      commit(result, 'Review saved');
      close();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <Modal
      title={(reopen ? 'Reopen ' : 'Review ') + (item === 'plan' ? 'plan and budget' : item + ' draft')}
      close={close}
    >
      <form className="stack" onSubmit={send}>
        <div className="copybox">
          {item === 'plan' ? r.report.budget : r.report.drafts.find((d) => d.channel === item)?.body}
        </div>
        {!reopen && (
          <label>
            Decision
            <select value={decision} onChange={(e) => set(e.target.value as Review['decision'])}>
              <option value="approved">Approve</option>
              <option value="changes">Request changes</option>
            </select>
          </label>
        )}
        <label>
          Reviewer name
          <input
            name="reviewer"
            defaultValue={sessionStorage.getItem('reviewer') || ''}
            maxLength={240}
            required
          />
        </label>
        <label>
          Review note {decision !== 'changes' && <small>Optional</small>}
          <textarea name="note" rows={2} required={decision === 'changes'} maxLength={500} />
        </label>
        {decision === 'approved' && (
          <label className="checkbox">
            <input type="checkbox" required />I have reviewed{' '}
            {item === 'plan' ? 'the plan, claims and proposed spend' : 'the wording, claims and channel'}{' '}
            and approve this version.
          </label>
        )}
        <ErrorLine error={error} />
        <button className="primary" disabled={busy}>
          <Check />
          {reopen ? 'Reopen review' : decision === 'approved' ? 'Confirm approval' : 'Request changes'}
        </button>
        <small>No content is sent or published by this action.</small>
      </form>
    </Modal>
  );
}
export function CampaignReport(props: Props) {
  const { r, tab, select, reuse, commit } = props;
  const [item, review] = useState('');
  const b = r.brief;
  if (r.status !== 'ready')
    return (
      <div className="narrow">
        <h1>{b.company}</h1>
        <div className="card form">
          {r.status === 'failed' ? (
            <>
              <h2>
                <TriangleAlert />
                Run failed
              </h2>
              <p>{r.error}</p>
              <button onClick={reuse}>Review brief</button>
            </>
          ) : (
            <>
              <h2>
                <Sparkles />
                Researching your campaign
              </h2>
              <p>Claude is working on the report. You can return to this run from Campaigns.</p>
              <div className="stages">
                {stages.map((s, i) => (
                  <div key={i} className={i + 1 <= r.step ? 'active' : ''}>
                    {i + 1 < r.step ? (
                      <CheckCheck />
                    ) : i + 1 === r.step ? (
                      <Activity className="pulse" />
                    ) : (
                      i + 1
                    )}
                    {s}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    );
  return (
    <>
      <div className="row between pagehead wrap">
        <div>
          <div className="row wrap">
            <h1>{b.company}</h1>
            <span className={'tag mode-' + r.mode}>{modes[r.mode]}</span>
          </div>
          <div className="meta row wrap">
            <span>
              <BriefcaseBusiness />
              {b.industry}
            </span>
            <span>
              <MapPin />
              {b.market}
            </span>
          </div>
        </div>
        <button className="reuse" onClick={reuse}>
          <NotebookPen />
          Reuse brief
        </button>
      </div>
      <div className="tabs" aria-label="Campaign sections">
        {tabs.map((label, i) => {
          const Icon = icons[i];
          return (
            <button key={label} aria-current={tab === i ? 'page' : undefined} onClick={() => select(i)}>
              <Icon />
              {label}
              {i === 3 && <span className="number">{r.report.drafts.length}</span>}
            </button>
          );
        })}
      </div>
      <div className="printlabel">
        {modes[r.mode]} · Review report only · {date(r.created)}
      </div>
      <div className={tab === 0 ? '' : 'printonly'}>
        <Overview r={r} />
      </div>
      <div className={tab === 1 ? '' : 'printonly'}>
        <Contacts {...props} />
      </div>
      <div className={tab === 2 ? '' : 'printonly'}>
        <Plan {...{ r, review }} />
      </div>
      <div className={tab === 3 ? '' : 'printonly'}>
        <section>
          <h2>Campaign drafts</h2>
          <p>
            Review drafts before use. Copying a draft does not publish it. Direct messages need a
            separate review for each recipient.
          </p>
          {r.report.drafts.map((d) => (
            <DraftCard key={d.channel} {...props} {...{ d, review }} />
          ))}
          <div className="card keywords">
            <h3>
              <Target />
              Target keywords
            </h3>
            <div className="row wrap">
              {r.report.keywords.map((k, i) => (
                <span key={i}>{k}</span>
              ))}
            </div>
          </div>
        </section>
      </div>
      {item && <Decision {...{ r, item, commit }} close={() => review('')} />}
    </>
  );
}
