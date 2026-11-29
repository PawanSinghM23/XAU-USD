import {VolumeLimit} from '../components/Operator'
import React,{useEffect,useState} from 'react'
import {api} from '../services/api'

export default function Strategies(){
  const [data,D]=useState(null),[error,E]=useState(''),[busy,B]=useState(false)
  async function load(){try{D((await api.get('/api/strategies')).data);E('')}catch{D(null);E('Cannot load strategy configuration.')}}
  useEffect(()=>{load()},[])
  async function update(row,side){
    if(!window.confirm('Change '+side.toUpperCase()+' entry permission for '+row.name+'?'))return
    B(true)
    try{await api.put('/api/strategies/'+row.name,{buy:row.buy,sell:row.sell,revision:row.revision,[side]:!row[side]});await load()}
    catch(e){E(e.response?.data?.detail||'Change failed')}
    finally{B(false)}
  }
  return <section className="page"><h1>Strategy permissions</h1><p>These restrictions apply to new broker submissions. Research runs have their own direction selector. Existing positions and orders are managed independently.</p>
  {error&&<p role="alert">{error}</p>}<button className="btn" onClick={load}>Refresh settings</button>
  {!data&&!error&&<p>Loading settings…</p>}{data&&<><p>{data.mode} · {data.editable?'Verified account':'Read only'}</p><div className="grid grid-2">{data.strategies.map(s=><article className="card" key={s.name}>
    <h2>{s.name.replaceAll('_',' ')}</h2><p>H4 bias · {s.alignment?.require_h1?'H1 direction required':'H1 context'} · M15 setup · M5 entry</p><a href={'/settings#edit-h1_'+s.name}>Configure H1 confirmation</a>
    <details><summary>Journal and performance</summary><StrategyActivity name={s.name}/></details>{['buy','sell'].map(side=><button className="btn" key={side} disabled={busy||!data.editable} aria-pressed={s[side]} onClick={()=>update(s,side)}>{side.toUpperCase()} {s[side]?'permitted':'blocked'}</button>)}<VolumeLimit kind="strategy" target={s.name} editable={data.editable}/></article>)}</div></>}</section>
}

function StrategyActivity({name}){
 const [data,D]=useState(null),[error,E]=useState('')
 async function load(){try{D((await api.get('/api/operator/strategy/'+name)).data);E('')}catch{E('Journal unavailable')}}
 return <div><button onClick={load}>Load strategy history</button><p>{error}</p>{data&&<><p>{data.trades} closed trades · net {data.net??'Unavailable'}</p>{Object.entries(data.statuses).map(([k,v])=><p key={k}>{k}: {v}</p>)}{data.recent.map(r=><p key={r.id}>Plan #{r.id} · {r.at} · {r.direction} · {r.status} · {r.reason}</p>)}</>}</div>
}
