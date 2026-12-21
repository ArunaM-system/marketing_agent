import { FormEvent, useEffect, useState } from 'react';
import { api } from './core';
import { ErrorLine } from './shared';

type State = {
  crm: { provider: string; connected: boolean; status: string; sync_enabled: boolean; contacts: number };
  email: { provider: string; connected: boolean; status: string; send_enabled: boolean; webhook_verified: boolean };
  activity: string;
};

export function Integrations({ notify }: { notify: (message: string) => void }) {
  const [state, setState] = useState<State>();
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [testRecipient, setTestRecipient] = useState('');
  const [busy, setBusy] = useState(false);
  async function load() {
    try {
      const [s, c] = await Promise.all([
        api<State>('/integrations'),
        api<{ field_mapping: Record<string, string> }>('/integrations/config'),
      ]);
      setState(s);
      setMapping(c.field_mapping);
      setError('');
    } catch (e) {
      setError((e as Error).message);
    }
  }
  useEffect(() => { void load(); }, []);

  async function connect() {
    setBusy(true);
    try {
      const value = await api<{ notice: string }>('/integrations/hubspot/authorize');
      notify(value.notice);
      await load();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function disconnect() {
    try {
      const value = await api<{ notice: string }>('/integrations/hubspot/disconnect', {});
      notify(value.notice);
      await load();
    } catch (e) { setError((e as Error).message); }
  }
  async function save() {
    try {
      const result = await api<{ notice: string }>('/integrations/config', { field_mapping: mapping }, 'PUT');
      notify(result.notice);
    } catch (e) { setError((e as Error).message); }
  }
  async function createDemoData() {
    setBusy(true);
    setError('');
    try {
      const result = await api<{ notice: string; contacts_total: number }>('/integrations/hubspot/demo-data', {});
      notify(result.notice + ` MOCK contacts: ${result.contacts_total}.`);
      await load();
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  }
  async function sendTest(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const result = await api<{ notice: string }>('/integrations/email/test?recipient=' + encodeURIComponent(testRecipient), {});
      notify(result.notice);
      setTestRecipient('');
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  }
  return <section className="narrow">
    <div className="pagehead"><h1>MOCK CRM & Brevo email</h1><p>HubSpot remains local MOCK mode. Brevo sends real email only after explicit approval.</p></div>
    <ErrorLine error={error} />
    {!state ? <p>Loading integration status…</p> : <>
      <div className="card leadcard">
        <h2>{state.crm.provider} CRM · {state.crm.status}</h2>
        <p>MOCK HubSpot stores contacts locally in this workspace. Contacts are matched by email before create/update. Only qualified leads with evidence-supported scoring can sync.</p>
        <div className="row wrap">
          <button onClick={() => window.open('/api/integrations/hubspot/contacts?limit=100', '_blank', 'noopener')}>View MOCK contacts</button>
          <button onClick={() => void disconnect()}>Reset MOCK connection</button>
        </div>
        <h3>Lead field mapping</h3>
        {Object.entries(mapping).map(([source, target]) => <label className="integrationmap" key={source}>{source}<input aria-label={'HubSpot ' + source} value={target} onChange={e => setMapping({ ...mapping, [source]: e.target.value })} /></label>)}
        <button onClick={() => void save()}>Save mapping</button>
        <div className="row wrap section">
          <button disabled={busy} onClick={() => void createDemoData()}>Create fictional demo data</button>
          <button onClick={() => window.open('/api/integrations/hubspot/contacts?limit=100', '_blank', 'noopener')}>View MOCK contacts · {state.crm.contacts}</button>
        </div>
        <p className="hint">Adds three clearly fictional `.test` contacts to this workspace’s local MOCK list only. They have no consent and cannot be emailed.</p>
      </div>
      <div className="card leadcard">
        <h2>{state.email.provider} · {state.email.status}</h2>
        <p>Live email is sent through Brevo after exact-preview approval. Consent attestations and workspace opt-outs are checked before send. Provider acceptance does not confirm delivery.</p>
        <form className="row wrap" onSubmit={sendTest}>
          <label>Send test email<input required type="email" value={testRecipient} onChange={e => setTestRecipient(e.target.value)} placeholder="you@example.com" /></label>
          <button disabled={busy || !state.email.send_enabled}>Send Test Email</button>
        </form>
        <p className="hint">Test emails are real messages. Configure BREVO_API_KEY and BREVO_FROM_EMAIL on the backend; delivery tracking requires verified webhooks.</p>
      </div>
      <p className="hint">{state.activity}</p>
    </>}
  </section>;
}