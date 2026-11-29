import {Review} from '../components/Operator'
import React,{useEffect,useState} from 'react'
import {api} from '../services/api'

export default function Plans(){
  const [pages,setPages]=useState([null]),[data,setData]=useState(null),[error,setError]=useState('')
  useEffect(()=>{
    let active=true
    setData(null);setError('')
    api.get('/api/plans',{params:{before:pages.at(-1)}}).then(r=>{if(active)setData(r.data)})
      .catch(()=>{if(active)setError('Could not read trade plans.')})
    return ()=>{active=false}
  },[pages])
  return <section className="page"><h1>Trade plans</h1><p>Recorded strategy decisions. An entry plan does not confirm a broker fill.</p>
    {error&&<p role="alert">{error}</p>}
    {!data&&!error&&<p>Loading plans…</p>}
    {data&&<><p>{data.mode} journal · newest first</p>{!data.plans.length&&<p>No recorded plans.</p>}
      {data.plans.map(p=><details className="card" key={p.id}><summary>#{p.id} · {p.strategy} · {p.direction} {p.symbol} · {p.status}</summary>
        <p>Entry {p.entry_price} · Stop {p.sl_price} · Target {p.tp_price} · Reward/risk {p.risk_reward}</p>
        <p>Created {p.timestamp} UTC · Expires {p.expiry_time} UTC</p><p>{p.invalidated_reason||p.reason}</p>
        <pre>{JSON.stringify({evidence:p.setup_state,reconfirmation:p.reconfirmation},null,2)}</pre><Review kind="plan" id={p.id} waiting={p.status==="WAITING"} onChange={()=>setPages([...pages])}/></details>)}
      <button className="btn" disabled={pages.length<2} onClick={()=>setPages(p=>p.slice(0,-1))}>Newer plans</button>
      <button className="btn" disabled={!data.next} onClick={()=>setPages(p=>[...p,data.next])}>Older plans</button></>}
    <button className="btn" onClick={()=>setPages([null])}>Refresh</button></section>
}
