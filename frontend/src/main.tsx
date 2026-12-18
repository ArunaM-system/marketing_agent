import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowRight,
  Ban,
  ChevronRight,
  ClipboardCheck,
  Download,
  FileDown,
  FolderOpen,
  History,
  Menu,
  Plus,
  Printer,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  X,
  LoaderCircle,
  CircleHelp,
  LockKeyhole,
  ContactRound,
  Cable,
  ChartNoAxesCombined,
} from 'lucide-react';
import '@fontsource-variable/geist';
import { api, Brief, Campaign, count, date, download, initials, modes, UserSession, Workspace } from './core';
import { BriefForm } from './BriefForm';
import { CampaignReport } from './Report';
import { Optout, Suppressions } from './Outreach';
import { Empty, ErrorLine, Modal, Status } from './shared';
import { Leads } from './Leads';
import { Integrations } from './Integrations';
import { Analytics } from './Analytics';
import './studio.css';

type Page = 'Campaigns' | 'Approvals' | 'Opt-outs' | 'Leads' | 'Integrations' | 'Analytics' | 'New campaign' | 'Agent report';
const nav = [
  ['Campaigns', FolderOpen],
  ['Approvals', ClipboardCheck],
  ['Opt-outs', Ban],
  ['Leads', ContactRound],
  ['Integrations', Cable],
  ['Analytics', ChartNoAxesCombined],
] as const;
function Listing({
  data,
  queue,
  open,
}: {
  data: Workspace;
  queue: boolean;
  open: (id: string, tab?: number, target?: string) => void;
}) {
  const [q, search] = useState('');
  const rows = data.runs.filter(
    (r) => r.brief.company.toLowerCase().includes(q.toLowerCase()) && (!queue || count(r) > 0),
  );
  return (
    <>
      <div className="row between wrap pagehead">
        <div>
          <h1>{queue ? 'Approvals' : 'Campaigns'}</h1>
          <p>
            {queue
              ? 'Plans and drafts that still need a decision.'
              : 'Open a report or reuse a saved brief.'}
          </p>
        </div>
        <label className="search">
          <Search />
          <input placeholder="Find a company" value={q} onChange={(e) => search(e.target.value)} />
        </label>
      </div>
      {!rows.length && (
        <Empty
          text={
            q
              ? 'No matching companies.'
              : queue
                ? 'All caught up. No pending reviews.'
                : 'Create your first campaign.'
          }
        />
      )}
      {rows.map((r) => (
        <div className="card listing" key={r.id}>
          <button className="listrow" onClick={() => open(r.id)}>
            <span className="avatar">{initials(r.brief.company)}</span>
            <div className="grow">
              <b>{r.brief.company}</b>
              <p>
                {modes[r.mode]} · {date(r.created)}
              </p>
            </div>
            <small>{r.status === 'ready' ? count(r) + ' pending' : r.status}</small>
            <ChevronRight />
          </button>
          {queue &&
            Object.entries(r.reviews)
              .filter(([, v]) => v.decision !== 'approved')
              .map(([item, v]) => (
                <button
                  className="listrow"
                  key={item}
                  onClick={() => open(r.id, item === 'plan' ? 2 : 3, item)}
                >
                  <span className="grow">{item === 'plan' ? 'Plan and budget' : item + ' draft'}</span>
                  <Status review={v} />
                  <ArrowRight />
                </button>
              ))}
        </div>
      ))}
    </>
  );
}
function App() {
  const [workspace, load] = useState<Workspace>();
  const [r, setRun] = useState<Campaign>();
  const [tab, select] = useState(0);
  const [page, setPage] = useState<Page>('Agent report');
  const [initial, prefill] = useState<Brief>();
  const [mobile, menu] = useState(false);
  const [modal, dialog] = useState('');
  const [optouts, suppress] = useState<Optout[]>([]);
  const [toast, tell] = useState('');
  const [error, fail] = useState('');
  const [locked, lock] = useState(false);
  const [account, setAccount] = useState<UserSession>();
  const [memberEmail, setMemberEmail] = useState('');
  const [loading, wait] = useState(false);
  const timer = useRef<number>();
  const sequence = useRef(0);
  function notify(msg: string) {
    tell(msg);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => tell(''), 3500);
  }
  function go(dest: Page) {
    setPage(dest);
    menu(false);
    dialog('');
    window.scrollTo(0, 0);
    fail('');
  }
  async function refresh() {
    const [data, items] = await Promise.all([api<Workspace>('/workspace'), api<Optout[]>('/optouts')]);
    load(data);
    suppress(items);
    return data;
  }
  async function loadSession() {
    const value = await api<UserSession>('/auth/session');
    setAccount(value);
    return value;
  }
  async function open(id: string, t = 0, target?: string) {
    const n = ++sequence.current;
    wait(true);
    menu(false);
    try {
      const result = await api<Campaign>('/runs/' + id);
      if (n !== sequence.current) return;
      setRun(result);
      select(t);
      go('Agent report');
      if (target)
        setTimeout(
          () => document.getElementById('item-' + target)?.scrollIntoView({ block: 'center' }),
          80,
        );
      localStorage.setItem('last', id);
      await refresh();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      if (n === sequence.current) wait(false);
    }
  }
  async function init() {
    fail('');
    try {
      await loadSession();
      const data = await refresh();
      lock(false);
      const last = localStorage.getItem('last');
      if (data.runs.length) await open(data.runs.find((x) => x.id === last)?.id || data.runs[0].id);
      else go('New campaign');
    } catch (e) {
      fail((e as Error).message);
    }
  }
  useEffect(() => {
    const onLock = () => lock(true);
    window.addEventListener('locked', onLock);
    void init().catch(() => lock(true));
    return () => window.removeEventListener('locked', onLock);
  }, []);
  useEffect(() => {
    if (!workspace?.runs.some((run) => run.status === 'running') && r?.status !== 'running') return;
    let stopped = false;
    const poll = window.setInterval(async () => {
      try {
        if (r?.status === 'running') {
          const value = await api<Campaign>('/runs/' + r.id);
          if (!stopped) setRun(value);
        }
        if (!stopped) await refresh();
      } catch (e) {
        if (!stopped) fail((e as Error).message);
      }
    }, 3000);
    return () => {
      stopped = true;
      window.clearInterval(poll);
    };
  }, [r?.id, r?.status, workspace?.runs.map((x) => x.status).join()]);
  function commit(value: Campaign, msg?: string) {
    setRun(value);
    load((prev) => prev && { ...prev, runs: prev.runs.map((s) => (s.id === value.id ? value : s)) });
    if (msg) notify(msg);
  }
  function form(brief?: Brief) {
    prefill(brief);
    go('New campaign');
  }
  function created(value: Campaign) {
    setRun(value);
    select(0);
    go('Agent report');
    localStorage.setItem('last', value.id);
    refresh().catch((e) => fail(e.message));
  }
  if (locked || !account)
    return (
      <div className="center">
        <form
          className="card form"
          onSubmit={(e) => {
            e.preventDefault();
            const values = new FormData(e.currentTarget);
            const email = String(values.get('email'));
            const password = String(values.get('password'));
            const action = String((e.nativeEvent as SubmitEvent).submitter && ((e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement).value || 'login');
            wait(true);
            fail('');
            api('/auth/' + action, { email, password })
              .then(() => { lock(false); return init(); })
              .catch((x) => fail((x as Error).message))
              .finally(() => wait(false));
          }}
        >
          <h2>
            <LockKeyhole />
            {locked ? 'Sign in to continue' : 'Welcome to Adople AI'}
          </h2>
          <label>
            Email address
            <input type="email" autoComplete="email" required name="email" />
          </label>
          <label>
            Password
            <input type="password" autoComplete={locked ? 'current-password' : 'new-password'} minLength={12} required name="password" />
          </label>
          <div className="row wrap">
            <button className="primary" name="action" value="login" disabled={loading}>Sign in</button>
            <button name="action" value="register" disabled={loading}>Create account</button>
          </div>
          <ErrorLine error={error} />
        </form>
      </div>
    );
  if (!workspace)
    return (
      <div className="center">
        {error ? (
          <div>
            <ErrorLine error={error} />
            <button onClick={init}>Retry</button>
          </div>
        ) : (
          <LoaderCircle className="spin" />
        )}
      </div>
    );
  const total = workspace.runs.reduce((a, b) => a + count(b), 0);
  const report = page === 'Agent report' && r;
  const selected = report ? 'Campaigns' : page;
  return (
    <>
      {mobile && <button className="shade" onClick={() => menu(false)} aria-label="Close menu" />}
      <aside className={mobile ? 'visible' : ''}>
        <div className="brand">
          <img src="/mark.svg" alt="" />
          Adople<span>AI</span>
          <button className="hamburger iconbtn" aria-label="Hide navigation" onClick={() => menu(false)}>
            <X />
          </button>
        </div>
        <button className="primary new" onClick={() => form()}>
          <Plus />
          New campaign
        </button>
        <div className="groupname">Workspace</div>
        <nav>
          {nav.map(([label, Icon]) => (
            <button
              key={label}
              className={selected === label ? 'selected' : ''}
              onClick={() => {
                go(label);
                refresh().catch((e) => fail(e.message));
              }}
            >
              <Icon />
              {label}
              {label === 'Approvals' && !!total && <span className="number">{total}</span>}
            </button>
          ))}
        </nav>
        <hr />
        <div className="groupname recentname">Recent campaigns</div>
        <nav className="recent">
          {workspace.runs.slice(0, 6).map((run) => (
            <button
              key={run.id}
              className={report && r?.id === run.id ? 'current' : ''}
              title={run.brief.company + ' · ' + date(run.created)}
              onClick={() => open(run.id)}
            >
              <span className="mini">{initials(run.brief.company)}</span>
              <span className="ell">{run.brief.company}</span>
            </button>
          ))}
        </nav>
        <div className="bottom">
          <nav>
            <button
              onClick={() => {
                menu(false);
                dialog('help');
              }}
            >
              <CircleHelp />
              How it works
            </button>
            <button
              onClick={() => {
                menu(false);
                dialog('settings');
              }}
            >
              <Settings2 />
              Settings
            </button>
          </nav>
          <div className="identity">
            <div className="avatar">A</div>
            <div>
              <b>Adople AI</b>
              <small>Local workspace</small>
            </div>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <div className="row crumb">
            <button
              aria-label="Show navigation"
              className="hamburger iconbtn"
              onClick={() => menu(true)}
            >
              <Menu />
            </button>
            {report || page === 'New campaign' ? (
              <>
                <button className="link" onClick={() => go('Campaigns')}>
                  Campaigns
                </button>
                <ChevronRight size={15} />
              </>
            ) : (
              <Sparkles size={16} />
            )}
            <b>{page}</b>
            {loading && <LoaderCircle size={15} className="spin" />}
          </div>
          {report && r.status === 'ready' && (
            <div className="row headeractions">
              <button className="ghost" aria-label="History" onClick={() => dialog('history')}>
                <History />
                <span>History</span>
              </button>
              <button aria-label="Export report" onClick={() => dialog('export')}>
                <Download />
                <span>Export report</span>
              </button>
            </div>
          )}
        </header>
        <div className="content">
          <div className="row wrap workspace-bar">
            <label>Workspace
              <select aria-label="Active workspace" value={account.active_workspace_id} onChange={(e) => {
                api('/auth/switch-workspace', { workspace_id: e.target.value }).then(() => init()).catch((x) => fail(x.message));
              }}>
                {account.workspaces.map((w) => <option key={w.id} value={w.id}>{w.name} · {w.role}</option>)}
              </select>
            </label>
            <form className="row workspace-create" onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const name = String(new FormData(form).get('workspace'));
              api('/auth/workspaces', { name }).then(() => { form.reset(); return init(); }).catch((x) => fail(x.message));
            }}>
              <label>New workspace<input name="workspace" required maxLength={120} /></label>
              <button type="submit">Create workspace</button>
            </form>
            <span>{account.email} · {account.active_role}</span>
          </div>
          <ErrorLine error={error} />
          {report && (
            <CampaignReport
              key={r.id}
              {...{ r, tab, select, commit, notify, optouts }}
              reuse={() => form(r.brief)}
            />
          )}
          {page === 'New campaign' && (
            <BriefForm
              key={initial?.company || 'new'}
              data={workspace}
              initial={initial}
              back={() => go(r ? 'Agent report' : 'Campaigns')}
              created={created}
            />
          )}
          {page === 'Opt-outs' && (
            <Suppressions
              items={optouts}
              refresh={async () => {
                await refresh();
              }}
            />
          )}
          {page === 'Leads' && <Leads campaigns={workspace.runs} notify={notify} />}
          {page === 'Integrations' && <Integrations notify={notify} />}
          {page === 'Analytics' && <Analytics campaigns={workspace.runs} />}
          {(page === 'Campaigns' || page === 'Approvals') && (
            <Listing key={page} data={workspace} queue={page === 'Approvals'} open={open} />
          )}
        </div>
      </main>
      {modal === 'export' && r && (
        <Modal title="Export report" close={() => dialog('')}>
          <div className="stack">
            <p>
              Includes the full plan, drafts and review status. Treat all unapproved material as
              internal.
            </p>
            <button
              onClick={() => {
                dialog('');
                setTimeout(() => window.print(), 100);
              }}
            >
              <Printer />
              Print or save as PDF
            </button>
            <button
              onClick={() => {
                const { recipients, events, ...report } = r;
                download(
                  'campaign-' + r.id.slice(0, 8) + '.json',
                  JSON.stringify(report, null, 2),
                  'application/json',
                );
                dialog('');
              }}
            >
              <FileDown />
              Download report JSON
            </button>
          </div>
        </Modal>
      )}
      {modal === 'history' && r && (
        <Modal title="Review history" close={() => dialog('')}>
          <div className="stack">
            {[...r.events].reverse().map((e, i) => (
              <div className="event" key={i}>
                <b>
                  {e.item === 'plan' ? 'Plan' : e.item} · {e.action}
                </b>
                <p>{e.note}</p>
                <small>
                  {e.reviewer} {new Date(e.time).toLocaleString()}
                </small>
              </div>
            ))}
            <div className="event">
              <b>Campaign created</b>
              <p>
                {modes[r.mode]} · {new Date(r.created).toLocaleString()}
              </p>
            </div>
          </div>
        </Modal>
      )}
      {modal === 'help' && (
        <Modal title="How it works" close={() => dialog('')}>
          <div className="stack">
            {[
              'Discover the company',
              'Diagnose growth problems',
              'Map decision-makers',
              'Plan 30 days',
              'Draft and review',
            ].map((name, i) => (
              <div key={name}>
                <b>
                  {i + 1}. {name}
                </b>
                <p>
                  {
                    [
                      'Start a new brief. Live mode uses Claude web search. Brief-only mode works offline.',
                      'Open a pain point to review its evidence and proposed action.',
                      'Check confidence and source links. Add verified recipients separately for direct messaging.',
                      'Review the weekly tasks, spend proposal and 60-day targets. Reuse the brief to revise the plan.',
                      'Edit and approve each draft. Record opt-outs immediately. This workspace never publishes or sends.',
                    ][i]
                  }
                </p>
              </div>
            ))}
            <button
              onClick={() =>
                api<Campaign>('/sample', {})
                  .then(created)
                  .catch((e) => notify(e.message))
              }
            >
              Show sample run
            </button>
          </div>
        </Modal>
      )}
      {modal === 'settings' && (
        <Modal title="Workspace settings" close={() => dialog('')}>
          <div className="stack">
            <div>
              <h3>Claude research</h3>
              <p>
                {workspace.live
                  ? 'API key configured. Live runs use your Anthropic account.'
                  : 'Set ANTHROPIC_API_KEY in backend/.env and restart the server to enable live research.'}
              </p>
            </div>
            <div>
              <h3>Company preferences</h3>
              <p>
                Use Reuse brief on any report to edit the company settings, channels and policies for
                your next run.
              </p>
            </div>
            <div>
              <h3>Review controls</h3>
              <p>
                Consent, verification and opt-out checks are always enforced for handoffs. Your team
                handles delivery, replies and withdrawal requests.
              </p>
            </div>
            <button onClick={() => go('Opt-outs')}>
              <ShieldCheck />
              Manage opt-outs
            </button>
            {account.active_role === 'owner' && (
              <form className="row workspace-create" onSubmit={(e) => {
                e.preventDefault();
                api('/auth/members', { email: memberEmail, role: 'member' })
                  .then((result: any) => { notify('Added ' + result.email + ' as a member.'); setMemberEmail(''); })
                  .catch((x) => fail(x.message));
              }}>
                <label>Add registered member<input type="email" required value={memberEmail} onChange={(e) => setMemberEmail(e.target.value)} /></label>
                <button type="submit">Add member</button>
              </form>
            )}
            <button onClick={() => {
              api('/auth/logout', {}, 'POST').finally(() => {
                setAccount(undefined);
                load(undefined);
                setRun(undefined);
                lock(true);
              });
            }}>Sign out</button>
          </div>
        </Modal>
      )}
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById('root')!).render(<App />);
