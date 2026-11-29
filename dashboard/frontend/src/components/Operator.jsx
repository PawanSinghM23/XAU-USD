import React,{useState,useEffect,useRef} from 'react'
import {api} from '../services/api'

// Retain the same command key after transport failure. The server compares payloads.
export function useCommand(){
  const pending=useRef(null),[busy,B]=useState(false),[message,M]=useState('')
  async function send(payload){
    const signature=JSON.stringify(payload)
    if(pending.current?.signature!==signature)pending.current={signature,key:crypto.randomUUID()}
    B(true)
    try{
      const {data}=await api.post('/api/operator/commands',{...payload,key:pending.current.key})
      pending.current=null;M(data.status+' · '+(data.result.reason||data.id));return data.status==='SUCCEEDED'?data:null
    }catch(e){M(e.response?.data?.detail?.toString()||'No receipt received. Retry the same request to check its outcome.');return null}
    finally{B(false)}
  }
  return {send,busy,message}
}
export function Review({kind,id,waiting,onChange}){
  const [rows,R]=useState([]),[err,E]=useState(''),[open,O]=useState(false)
  const cmd=useCommand(),target=String(id)
  async function load(){try{R((await api.get('/api/operator/commands',{params:{target:kind+':'+target}})).data);E('')}catch{E('Review history unavailable')}}
  useEffect(()=>{if(open)load()},[open,kind,id])
  return <details onToggle={e=>O(e.currentTarget.open)}><summary>Review {kind} #{id}</summary>
    {open&&<><form onSubmit={async e=>{e.preventDefault();const f=e.currentTarget,p=Object.fromEntries(new FormData(f));if(['reject','cancel'].includes(p.action)&&!confirm('Withdraw this waiting plan?'))return;for(const k of ["related_plan","related_trade"])if(p[k])p[k]=Number(p[k]);else delete p[k];const r=await cmd.send({...p,kind,target});await load();if(r){f.reset();onChange?.()}}}>
    <label>Action <select name="action"><option value="note">Investigation note</option><option value="review">Mark reviewed</option>{kind==='request'&&<option value="acknowledge">Acknowledge alert</option>}{waiting&&<><option value="endorse">Endorse evidence (no submission)</option><option value="expire">Confirm elapsed expiry</option><option value="reject">Reject plan</option><option value="cancel">Cancel plan</option></>}</select></label>
    <label>Note <textarea name="note" maxLength="2000"/></label><label>Tag <input name="tag" maxLength="60"/></label>
    {kind==="request"&&<><label>Related plan ID <input type="number" min="1" name="related_plan"/></label><label>Related trade ID <input type="number" min="1" name="related_trade"/></label></>}<button disabled={cmd.busy}>Save decision</button></form><p role="status">{cmd.message||err}</p>
    <ul>{rows.map(r=><li key={r.id}>{r.completed} · {r.action} · {r.status} · {r.result.note||r.result.reason} {r.result.tag} · {r.operator} {Object.entries(r.result.links||{}).map(([k,v])=>k+" #"+v).join(", ")}</li>)}</ul></>}</details>
}
export function SavedReports(){
 const cmd=useCommand(),[rows,R]=useState([]),[error,E]=useState(''),[selected,S]=useState(null)
 async function load(){try{R((await api.get('/api/operator/reports')).data);E('')}catch{E('Saved reports unavailable')}}
 useEffect(()=>{load()},[])
 const [compare,Compare]=useState([])
 const today=new Date().toISOString().slice(0,10)
 async function download(fmt){try{const {data}=await api.get('/api/operator/reports/'+selected.id+'/'+fmt,{responseType:'blob'});const a=document.createElement('a'),u=URL.createObjectURL(data);a.href=u;a.download='closed-'+selected.id+'.'+fmt;a.click();setTimeout(()=>URL.revokeObjectURL(u),2000)}catch{E('Could not download saved report')}}
 return <section className="card"><h2>Saved trade analysis</h2><form onSubmit={async e=>{e.preventDefault();const row=await cmd.send({kind:'report',target:'closed',action:'generate',...Object.fromEntries(new FormData(e.currentTarget))});if(row){S(row);await load()}}}>
 <label>From UTC <input required type="date" name="start" defaultValue={today}/></label> <label>Through UTC <input required type="date" name="end" defaultValue={today}/></label>
 <label>Strategy <input name="strategy" placeholder="All strategies"/></label><label>Direction <select name="direction"><option value="">Both</option><option>BUY</option><option>SELL</option></select></label>
 <button disabled={cmd.busy}>Generate and save report</button></form><p role="status">{cmd.message||error}</p>
 {compare.length>0&&<table><caption>Selected report snapshots · compare periods and strategy filters before interpreting net results</caption><thead><tr>{['Mode','From','Through','Strategy','Direction','Trades','Net'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{rows.filter(r=>compare.includes(r.id)).map(r=><tr key={r.id}>{[r.result.mode,r.result.start,r.result.end,r.result.strategy||'All',r.result.direction||'Both',r.result.count,r.result.net].map((v,i)=><td key={i}>{v}</td>)}</tr>)}</tbody></table>}
 {rows.map(r=><p key={r.id}>{!r.result.records&&<label><input type="checkbox" checked={compare.includes(r.id)} onChange={e=>Compare(e.target.checked?[...compare,r.id]:compare.filter(x=>x!==r.id))}/>Compare</label>}{r.completed} · {r.result.type||r.result.start+" – "+r.result.end} · {r.result.count} records <button onClick={()=>S(r)}>Preview</button> <button disabled={cmd.busy} onClick={async()=>{if(confirm('Archive this report?')&&await cmd.send({kind:'report',action:'archive',target:r.id})){S(null);await load()}}}>Archive</button></p>)}
 {selected&&<article><h3>{selected.result.mode.toUpperCase()} · {selected.result.count} records</h3>{selected.result.records?<div style={{maxHeight:300,overflow:"auto"}}><pre>{JSON.stringify(selected.result.records,null,2)}</pre></div>:<p>Net realized: {selected.result.net}</p>}{selected.result.groups?.map((g,i)=><p key={i}>{g.strategy||'Unattributed'} · {g.direction} · {g.trades} trades · net {g.net}</p>)}{['json','csv','pdf','html'].map(fmt=><button key={fmt} onClick={()=>download(fmt)}>Download {fmt.toUpperCase()}</button>)}</article>}</section>
}
export function Preferences(){
 const cmd=useCommand(),[cfg,C]=useState(null),[value,V]=useState(500),[error,E]=useState(''),[records,R]=useState([])
 async function load(){try{const p=(await api.get('/api/operator/preferences')).data;C(p);V(p.history_rows);R((await api.get('/api/operator/commands',{params:{target:'settings:history'}})).data);E('')}catch{E('Settings unavailable')}}
 useEffect(()=>{load()},[])
 return <section className="card"><h3>History workspace</h3><p>Effective limit: {cfg?.history_rows??'unknown'} closed trades. Applies when History is opened.</p><form onSubmit={async e=>{e.preventDefault();if(await cmd.send({kind:'settings',target:'history',action:'preferences',expected_revision:cfg.revision,history_rows:Number(value)}))await load()}}><label>History rows (1–500) <input type="number" required min="1" max="500" value={value} onChange={e=>V(e.target.value)}/></label>
 <button disabled={!cfg||cmd.busy}>Save workspace setting</button> <button type="button" onClick={()=>V(500)}>Restore default</button> <button type="button" onClick={load}>Discard</button></form><p role="status">{cmd.message||error}</p><details><summary>Configuration history</summary>{records.map(r=><p key={r.id}>{r.completed} · {r.status} · {r.result.history_rows||r.result.reason}</p>)}</details></section>
}

export function VolumeLimit({kind,target}){
 const cmd=useCommand(),[rows,R]=useState(null),[value,V]=useState(''),[error,E]=useState('')
 const [limit,L]=useState(null),editable=limit?.editable
 async function load(){try{const meta=(await api.get('/api/operator/limits/'+kind+'/'+encodeURIComponent(target))).data;L(meta);const h=(await api.get('/api/operator/commands',{params:{target:kind+':'+target}})).data;R(h);V(meta.max_lots??'');E('')}catch{E('Limit unavailable');R(null)}}
 useEffect(()=>{load()},[target])
 return <details><summary>Additional volume ceiling</summary><p>Checked at final order admission. Leave blank for the reviewed broker and portfolio limits.</p><form onSubmit={async e=>{e.preventDefault();if(confirm('Apply the displayed lot ceiling to future entries?')&&await cmd.send({kind,target,action:'volume_cap',expected_revision:limit.revision,max_lots:value===''?null:Number(value)}))await load()}}>
 <label>Maximum lots <input disabled={!editable} type="number" min="0.00000001" step="any" value={value} onChange={e=>V(e.target.value)}/></label><button disabled={!editable||rows===null||cmd.busy}>Save limit</button></form>{!editable&&<p>Requires a verified trading account and independent LIVE authorization in LIVE mode.</p>}<p role="status">{cmd.message||error}</p>{rows?.map(r=><p key={r.id}>{r.completed} · {r.status} · {r.action==='directions'?'BUY '+r.result.buy+' · SELL '+r.result.sell:r.result.max_lots??r.result.reason??'Default'}</p>)}</details>
}

export function ExportSelection({target,ids}){
 const cmd=useCommand()
 return <div><button disabled={cmd.busy||!ids.length||ids.length>500} onClick={()=>cmd.send({kind:"report",target,action:"generate",ids})}>Save {ids.length} records for export</button><span role="status">{cmd.message}</span> <a href="/reports">Open saved reports for CSV, JSON, PDF or HTML</a></div>
}

export function EngineProfile(){
 const cmd=useCommand(),[model,M]=useState(null),[draft,D]=useState({}),[preview,P]=useState(false),[error,E]=useState('')
 async function load(){try{const {data}=await api.get('/api/operator/profile');M(data);D(data.requested);P(false);E('')}catch{E('Engine configuration unavailable')}}
 useEffect(()=>{load()},[])
 const dirty=model&&JSON.stringify(draft)!==JSON.stringify(model.requested)
 useEffect(()=>{const warn=e=>{if(dirty){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',warn);return()=>window.removeEventListener('beforeunload',warn)},[dirty])
 if(!model)return <p>{error||'Loading engine profile…'}</p>
 const fields=Object.keys(model.defaults)
 return <section className="card"><h2>Engine settings</h2><p>Source: reviewed host configuration plus this account’s saved profile. Restart the operator host to apply saved changes before starting the next agent. Existing positions retain their recorded entry facts.</p>
 <p>{model.running_revision!==model.revision?'A saved profile is awaiting restart.':'No pending profile changes.'}</p>
 {!model.editable&&<p>Read only: a verified trading agent and an independent grant in LIVE mode are required.</p>}
<<<<<<< HEAD
 <form onSubmit={async e=>{e.preventDefault();if(!preview){try{const {data}=await api.post('/api/operator/profile/validate',{expected_revision:model.revision,overrides:draft});P(data.changes);E('')}catch(err){E(typeof err.response?.data?.detail==='string'?err.response.data.detail:'Profile could not be validated.')}return}if(await cmd.send({kind:'settings',target:'engine',action:'profile',overrides:draft,expected_revision:model.revision}))await load()}}>
 <div className="table-container"><table><thead><tr><th>Setting</th><th>Running</th><th>Reviewed boundary</th><th>Requested after restart</th></tr></thead><tbody>{fields.map(k=><tr key={k} id={"edit-"+k}><th>{k.replaceAll('_',' ')} ({model.units[k]})</th><td>{model.effective[k]}</td><td>{model.direction[k]==='down'?'≤':'≥'} {model.defaults[k]}</td><td>{model.units[k]==='toggle'?<select aria-label={k.replaceAll('_',' ')} disabled={!model.editable} value={draft[k]??''} onChange={e=>{const n={...draft};if(e.target.value==='')delete n[k];else n[k]=Number(e.target.value);D(n);P(false)}}><option value="">Reviewed default ({model.defaults[k]?'on':'off'})</option>{[0,1].filter(v=>model.direction[k]==='up'?v>=model.defaults[k]:v<=model.defaults[k]).map(v=><option key={v} value={v}>{v?'On':'Off'}</option>)}</select>:<input type="number" aria-label={k.replaceAll('_',' ')} disabled={!model.editable} min={model.direction[k]==='up'?model.defaults[k]:'0.000001'} max={model.direction[k]==='down'?model.defaults[k]:100000} step={['positions','pending','daily_trades'].includes(k)?1:'any'} placeholder={'Default: '+model.defaults[k]} value={draft[k]??''} onChange={e=>{const n={...draft};if(e.target.value==='')delete n[k];else n[k]=Number(e.target.value);D(n);P(false)}}/>}</td></tr>)}</tbody></table></div>
 {preview&&<p>Review: {preview.map(c=>c.field.replaceAll('_',' ')+': '+c.before+' → '+c.after+' '+c.unit).join('; ')||'No effective value changes'}</p>}
 <button disabled={!model.editable||cmd.busy||!dirty}>{preview?'Save for next startup':'Validate and preview'}</button> <button type="button" onClick={()=>{D({});P(false)}} disabled={!model.editable}>Restore reviewed defaults</button> <button type="button" onClick={load}>Discard profile changes</button></form>
 <p role="status">{error||cmd.message}</p><details><summary>Engine configuration history</summary>{model.history.map(r=><p key={r.id}>{r.completed} · {r.status} · {r.id}</p>)}</details></section>
=======
 <form onSubmit={async e=>{e.preventDefault();if(!preview){P(true);return}if(await cmd.send({kind:'settings',target:'engine',action:'profile',overrides:draft,expected_revision:model.revision}))await load()}}>
 <div className="table-container"><table><thead><tr><th>Setting</th><th>Running</th><th>Reviewed boundary</th><th>Requested after restart</th></tr></thead><tbody>{fields.map(k=><tr key={k} id={"edit-"+k}><th>{k.replaceAll('_',' ')} ({model.units[k]})</th><td>{model.effective[k]}</td><td>{model.direction[k]==='down'?'≤':'≥'} {model.defaults[k]}</td><td>{model.units[k]==='toggle'?<select aria-label={k.replaceAll('_',' ')} disabled={!model.editable} value={draft[k]??''} onChange={e=>{const n={...draft};if(e.target.value==='')delete n[k];else n[k]=Number(e.target.value);D(n);P(false)}}><option value="">Reviewed default ({model.defaults[k]?'on':'off'})</option>{[0,1].filter(v=>model.direction[k]==='up'?v>=model.defaults[k]:v<=model.defaults[k]).map(v=><option key={v} value={v}>{v?'On':'Off'}</option>)}</select>:<input type="number" aria-label={k.replaceAll('_',' ')} disabled={!model.editable} min={model.direction[k]==='up'?model.defaults[k]:'0.000001'} max={model.direction[k]==='down'?model.defaults[k]:100000} step={['positions','pending','daily_trades'].includes(k)?1:'any'} placeholder={'Default: '+model.defaults[k]} value={draft[k]??''} onChange={e=>{const n={...draft};if(e.target.value==='')delete n[k];else n[k]=Number(e.target.value);D(n);P(false)}}/>}</td></tr>)}</tbody></table></div>
 {preview&&<p>Review: {fields.filter(k=>draft[k]!==model.requested[k]).map(k=>k.replaceAll('_',' ')+': '+(draft[k]??'reviewed default')).join('; ')||'No changes'}</p>}
 <button disabled={!model.editable||cmd.busy||!dirty}>{preview?'Save for next startup':'Validate and preview'}</button> <button type="button" onClick={()=>{D({});P(false)}} disabled={!model.editable}>Restore reviewed defaults</button> <button type="button" onClick={load}>Discard profile changes</button></form>
 <p role="status">{cmd.message||error}</p><details><summary>Engine configuration history</summary>{model.history.map(r=><p key={r.id}>{r.completed} · {r.status} · {r.id}</p>)}</details></section>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
}
export function TicketAudit({ticket}){
 const [rows,R]=useState(null),[message,M]=useState('')
 async function load(){try{const {data}=await api.get('/api/operator/tickets/'+ticket);R(data.events);M('')}catch{M('Ticket events unavailable')}}
 return <details onToggle={e=>{if(e.currentTarget.open)load()}}><summary>Ticket {ticket} events</summary><p>{message||(!rows?'Loading…':!rows.length?'No matching local events.':'Latest 100 records of each kind · UTC')}</p>{rows?.map(r=><p key={r.type+r.id}>{r.at} · {r.type} #{r.id} · {r.state||'unspecified'} {r.before!=null?' · '+r.before+' → '+r.after:''}</p>)}</details>
}
