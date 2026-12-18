import { useEffect, useState } from 'react';
import { api } from './core';
import { ErrorLine } from './shared';

type State = { crm: { provider: string; connected: boolean; status: string; sync_enabled: boolean }; email: { provider: string; connected: boolean; status: string; send_enabled: boolean } };
export function Integrations({ notify }: { notify: (message: string) => void }) {
  const [state, setState] = useState<State>(); const [mapping, setMapping] = useState<Record<string,string>>({}); const [error,setError]=useState('');
  async function load() { try { const [s,c]=await Promise.all([api<State>('/integrations'),api<{field_mapping:Record<string,string>}>('/integrations/config')]); setState(s);setMapping(c.field_mapping); } catch(e) {setError((e as Error).message);} }
  useEffect(()=>{void load();},[]);
  async function save() { try {const r=await api<{notice:string}>('/integrations/config',{field_mapping:mapping},'PUT');notify(r.notice);}catch(e){setError((e as Error).message);} }
  return <section className="narrow"><div className="pagehead"><h1>CRM & outbound integrations</h1><p>Provider status reflects real connectivity. No provider is connected in this deployment.</p></div><ErrorLine error={error}/>{!state?<p>Loading integration status…</p>:<><div className="card leadcard"><h2>{state.crm.provider} CRM · {state.crm.status}</h2><p>Connection status: Not Connected. Sync is disabled. Configure credentials only in a server-side secret manager and complete an official API adapter before use.</p><h3>Lead field mapping</h3>{Object.entries(mapping).map(([source,target])=><label className="integrationmap" key={source}>{source}<input value={target} onChange={e=>setMapping({...mapping,[source]:e.target.value})}/></label>)}<button onClick={()=>void save()}>Save mapping</button></div><div className="card leadcard"><h2>Email · {state.email.status}</h2><p>Sending is disabled. The existing recipient-specific preview, human approval, consent and opt-out checks support manual handoff only. No delivery, opens or clicks are reported.</p></div></>}</section>;
}