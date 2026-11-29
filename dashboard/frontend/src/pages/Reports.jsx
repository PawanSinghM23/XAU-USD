import {SavedReports} from '../components/Operator'
import React,{useState} from 'react'
import {api} from '../services/api'
export default function Reports(){
  const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  async function submit(e){
    e.preventDefault();const params=Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true);setError('');setData(null)
    try{setData((await api.get('/api/reports/closed',{params})).data)}
    catch(err){setError(err.response?.data?.detail||'Report unavailable')}
    finally{setBusy(false)}
  }
  return <section className="page"><h1>Realized trading reports</h1><p>Closed trades from the selected mode’s journal. Amounts are in the account currency.</p>
    <SavedReports/><form className="card" onSubmit={submit}><label>Period <select name="period">{['daily','weekly','monthly'].map(p=><option key={p}>{p}</option>)}</select></label>
    <label>Date within period <input type="date" name="day" defaultValue={new Date().toISOString().slice(0,10)} required/></label>
    <label>Calendar timezone <input name="zone" defaultValue="UTC" required/></label><button className="btn" disabled={busy}>Generate report</button></form>
    {error&&<p role="alert">{error}</p>}{data&&<article className="card"><h2>{data.mode} · {data.count} closed trades</h2><p>{data.start} to {data.end} (end exclusive) · Net {data.net.toLocaleString()}</p>
    {data.count>0?<table><thead><tr>{['Strategy','Direction','Trades','Net','Commission','Swap'].map(c=><th key={c}>{c}</th>)}</tr></thead>
    <tbody>{data.groups.map((r,i)=><tr key={i}>{[r.strategy??'Unattributed',r.direction,r.trades,r.net,r.commission,r.swap].map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table>:<p>No closures in this period.</p>}</article>}
  </section>
}
