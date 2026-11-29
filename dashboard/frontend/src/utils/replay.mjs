// Keep unavailable trade facts last in either sort direction.
export function compareLedger(a,b,read,ascending){
  const x=read(a),y=read(b)
  const missing=v=>v==null || (typeof v==='number'&&!Number.isFinite(v))
  if(missing(x)||missing(y))return Number(missing(x))-Number(missing(y))
  const delta=typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y))
  return ascending?delta:-delta
}

export function rejectedPlans(events,search){
  const offered=new Map(events.filter(e=>e.strategy).map(e=>[e.key,e.strategy]))
  const query=search.toLowerCase()
  return events.filter(e=>['REJECTED','INVALIDATED','EXPIRED'].includes(e.state))
    .map(e=>({...e,strategy:e.strategy??offered.get(e.key)}))
    .filter(e=>[e.key,e.reason,e.state,e.strategy].join(' ').toLowerCase().includes(query)).reverse()
}
