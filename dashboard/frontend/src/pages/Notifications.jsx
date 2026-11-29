import React,{useEffect,useRef,useState} from 'react'
import {Link} from 'react-router-dom'
import {api} from '../services/api'

export default function Notifications({role}){
  const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const pending=useRef(null)
  async function refresh(){
    try{setData((await api.get('/api/notifications')).data);setError('')}
    catch{setData(null);setError('Notification status unavailable.')}
  }
  useEffect(()=>{refresh();const timer=setInterval(refresh,10000);return()=>clearInterval(timer)},[])
  async function check(){
    if(!pending.current && !window.confirm('Send one test message to the configured Telegram chat?'))return
    pending.current??=crypto.randomUUID()
    setBusy(true)
    try{await api.post('/api/notifications/test',{key:pending.current});pending.current=null;await refresh()}
    catch{setError('No receipt received. Retry this check to look up its outcome.')}
    finally{setBusy(false)}
  }
  return <main><h1>Notifications</h1><p>Monitor the Telegram connection and verify delivery to the configured chat.</p>
    {error&&<p role="alert">{error}</p>}{!data&&!error&&<p>Loading notification health…</p>}
    {data&&<><section className="card"><h2>Telegram polling</h2><p>State: {data.polling.state.replaceAll('_',' ')} · Last successful poll: {data.polling.last_success_utc??'None recorded'}</p>
      <p>Daily reports: {data.daily_reports?'Enabled':'Disabled'} · <Link to="/settings#edit-daily_report">Manage daily reports</Link></p>
      <button onClick={refresh}>Refresh status</button> <button disabled={busy||role!=='operator'||data.polling.state==='disabled'} onClick={check}>{pending.current?'Check delivery receipt':'Send test notification'}</button>
      {data.polling.state==='disabled'&&<p>Configure Telegram privately on the operator host to enable delivery.</p>}</section>
      <section className="card"><h2>Delivery history</h2>{data.checks.length?<table><thead><tr><th>Requested UTC</th><th>Operator</th><th>Outcome</th><th>Receipt</th></tr></thead><tbody>{data.checks.map(r=><tr key={r.id}><td>{r.requested}</td><td>{r.operator}</td><td>{r.status}</td><td>{r.result.reason??'Outbound notification'}</td></tr>)}</tbody></table>:<p>No deliveries recorded for this environment.</p>}</section></>}</main>
}
