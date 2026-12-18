import { useState, FormEvent } from 'react';
import { Ban, CheckCircle2, Copy, ShieldCheck, UserPlus } from 'lucide-react';
import { api, Campaign, Commit, copy, date, endpoint, Notice } from './core';
import { Empty, ErrorLine, Modal } from './shared';

export type Optout = { address: string; created: string };
export function Suppressions({ items, refresh }: { items: Optout[]; refresh: () => Promise<void> }) {
  const [value, set] = useState('');
  const [error, fail] = useState('');
  const [busy, wait] = useState(false);
  async function add(e: FormEvent) {
    e.preventDefault();
    wait(true);
    fail('');
    try {
      await api('/optouts', { address: value });
      set('');
      await refresh();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="narrow">
      <h1>Opt-outs</h1>
      <p>
        Record unsubscribe and STOP requests here before preparing any further messages. Blocks apply
        across this workspace.
      </p>
      <form className="card form" onSubmit={add}>
        <label>
          Email address or phone number
          <input
            required
            maxLength={240}
            value={value}
            placeholder="name@company.com or +919876543210"
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <div className="row between wrap">
          <small>Adding a destination permanently blocks future handoffs.</small>
          <button disabled={busy}>
            <Ban />
            Block destination
          </button>
        </div>
        <ErrorLine error={error} />
      </form>
      <h2 className="section">Blocked destinations · {items.length}</h2>
      {items.length ? (
        <div className="card">
          {items.map((o) => (
            <div className="listrow" key={o.address}>
              <strong>{o.address}</strong>
              <small>{date(o.created)}</small>
            </div>
          ))}
        </div>
      ) : (
        <Empty text="No opt-outs recorded." />
      )}
    </div>
  );
}
export function Recipients({ r, commit, optouts }: { r: Campaign; commit: Commit; optouts: Optout[] }) {
  const [adding, toggle] = useState(false);
  const [error, fail] = useState('');
  const [busy, wait] = useState(false);
  const channels = r.brief.channels.filter((x) => ['Email', 'WhatsApp'].includes(x));
  if (!channels.length || r.mode === 'sample') return null;
  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    fail('');
    const input = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const result = await api<Campaign>(endpoint(r, 'recipients'), {
        ...input,
        verified: true,
        consent: true,
        version: r.version,
      });
      commit(result, 'Verification recorded');
      toggle(false);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <div className="row between wrap section">
        <h2>Verified recipients</h2>
        <button onClick={() => toggle(true)}>
          <UserPlus />
          Add recipient
        </button>
      </div>
      <p>Only independently verified, opted-in destinations can be used for a message handoff.</p>
      {r.recipients.length ? (
        <div className="card">
          {r.recipients.map((p) => (
            <div className="listrow" key={p.id}>
              <div>
                <b>{p.name}</b>
                <p>
                  {p.address} · {p.channel}
                </p>
              </div>
              <a href={p.source} target="_blank" rel="noreferrer">
                Source
              </a>
              {optouts.some((o) => o.address === p.address) ? (
                <span className="tag changes">Blocked</span>
              ) : (
                <span className="tag approved">Consent · {p.consent_date}</span>
              )}
            </div>
          ))}
        </div>
      ) : (
        <Empty text="No verified recipients added to this campaign." />
      )}
      {adding && (
        <Modal title="Add verified recipient" close={() => toggle(false)}>
          <form className="stack" onSubmit={add}>
            <div className="grid2">
              <label>
                Full name
                <input required name="name" maxLength={240} />
              </label>
              <label>
                Town <small>Optional</small>
                <input name="town" maxLength={100} />
              </label>
            </div>
            <label>
              Channel
              <select name="channel">
                {channels.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label>
              Destination
              <input
                name="address"
                required
                maxLength={240}
                placeholder="Email or international phone number"
              />
            </label>
            <label>
              Verification source
              <input
                name="source"
                required
                type="url"
                maxLength={240}
                placeholder="https://company.com/team"
              />
            </label>
            <div className="grid2">
              <label>
                Consent date
                <input required type="date" name="consent_date" />
              </label>
              <label>
                Consent evidence
                <input required name="proof" maxLength={240} placeholder="Record ID or source" />
              </label>
            </div>
            <label className="checkbox">
              <input required type="checkbox" />I checked the identity and destination against the
              source.
            </label>
            <div className="checks">
              <b>Check the applicable outreach rules</b>
              {r.brief.policies.includes('DPDP') && (
                <p>
                  DPDP · Check that the notice covers this purpose and explains how to withdraw consent.
                </p>
              )}
              {r.brief.policies.includes('GDPR') && (
                <p>GDPR · Check the consent record and the process for objections and withdrawal.</p>
              )}
              {r.brief.policies.includes('CAN-SPAM') && (
                <p>
                  CAN-SPAM · Check sender identity, subject, postal address and reply-based opt-out
                  before email delivery.
                </p>
              )}
            </div>
            <label className="checkbox">
              <input required type="checkbox" />I verified opt-in for this company, purpose and channel
              under {r.brief.policies.join(', ')}.
            </label>
            <ErrorLine error={error} />
            <button className="primary" disabled={busy}>
              <ShieldCheck />
              Save verification
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
type Message = { body: string; address: string; digest: string; channel: string };
export function Handoff({
  r,
  channel,
  close,
  commit,
  notify,
}: {
  r: Campaign;
  channel: string;
  close: () => void;
  commit: Commit;
  notify: Notice;
}) {
  const [fields, set] = useState({ sender: '', postal: '', recipient: '' });
  const [message, show] = useState<Message>();
  const [done, finish] = useState(false);
  const [error, fail] = useState('');
  const [busy, wait] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    wait(true);
    fail('');
    const input = { ...fields, version: r.version };
    try {
      if (!message) {
        show(await api<Message>(endpoint(r, 'preview'), input));
      } else {
        const result = await api<{ message: Message; run: Campaign }>(endpoint(r, 'handoff'), {
          ...input,
          digest: message.digest,
          approved: true,
        });
        show(result.message);
        finish(true);
        commit(result.run);
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <Modal title={channel + ' handoff'} close={close}>
      <form className="stack" onSubmit={submit}>
        {!message ? (
          <>
            <label>
              Verified recipient
              <select
                required
                value={fields.recipient}
                onChange={(e) => set({ ...fields, recipient: e.target.value })}
              >
                <option value="">Select recipient</option>
                {r.recipients
                  .filter((x) => x.channel === channel)
                  .map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name} · {x.address}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Sender name
              <input
                required
                maxLength={240}
                value={fields.sender}
                onChange={(e) => set({ ...fields, sender: e.target.value })}
              />
            </label>
            <label>
              Business postal address
              <input
                required
                maxLength={240}
                value={fields.postal}
                onChange={(e) => set({ ...fields, postal: e.target.value })}
              />
            </label>
          </>
        ) : (
          <>
            <b>To {message.address}</b>
            <div className="copybox">{message.body}</div>
            {!done && (
              <label className="checkbox">
                <input type="checkbox" required />I approve this exact message for this recipient and
                have checked consent, identity, claims and the monitored reply channel.
              </label>
            )}
          </>
        )}
        <ErrorLine error={error} />
        {done ? (
          <>
            <p className="hint">
              <CheckCircle2 />
              Approved for manual delivery. Nothing has been sent.
            </p>
            <button type="button" className="primary" onClick={() => copy(message!.body, notify)}>
              <Copy />
              Copy final message
            </button>
          </>
        ) : (
          <button className="primary" disabled={busy}>
            {message ? 'Approve handoff' : 'Preview message'}
          </button>
        )}
      </form>
    </Modal>
  );
}
