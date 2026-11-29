import {rejectedPlans} from '../utils/replay.mjs'
import React, {useState} from 'react'

export function Facts({value}) {
  if(value == null) return <>Unavailable</>
  if(Array.isArray(value)) return value.length ? <ul>{value.map((item,i)=><li key={i}><Facts value={item}/></li>)}</ul> : <>None</>
  if(typeof value !== 'object') return <>{typeof value==='boolean'?(value?'Yes':'No'):String(value)}</>
  return <dl className="research-facts">{Object.entries(value).map(([k,v])=><div key={k}><dt>{k.replaceAll('_',' ')}</dt><dd><Facts value={v}/></dd></div>)}</dl>
}

export function RejectedPlans({events=[]}){
  const [query,setQuery]=useState(''),[page,setPage]=useState(0)
  const rows=rejectedPlans(events,query)
  return <section id="rejections" className="card"><h3>Rejected plans · {rows.length}</h3>
    <label>Search plans <input value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}} placeholder="Strategy, reason or plan ID"/></label>
    {rows.length?<div className="table-container"><table><thead><tr>{['Decision time (UTC)','Strategy','Outcome','Reason','Plan ID'].map(t=><th key={t}>{t}</th>)}</tr></thead>
    <tbody>{rows.slice(page*25,page*25+25).map((e,i)=><tr key={i}><td>{e.time}</td><td>{e.strategy??'Unavailable'}</td><td>{e.state}</td><td>{e.reason}</td><td>{e.key}</td></tr>)}</tbody></table></div>:<p>No matching rejection, invalidation or expiry in this evaluation.</p>}
    <button disabled={!page} onClick={()=>setPage(page-1)}>Previous decisions</button> <button disabled={(page+1)*25>=rows.length} onClick={()=>setPage(page+1)}>Next decisions</button></section>
}
