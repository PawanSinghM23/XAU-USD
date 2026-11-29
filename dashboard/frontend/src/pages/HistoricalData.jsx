import React,{useEffect,useState} from 'react'
import {Link} from 'react-router-dom'
<<<<<<< HEAD
import {Facts} from '../components/ResearchDetails'
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import DatasetImport from './DatasetImport'
import {api} from '../services/api'
const err=e=>typeof e.response?.data?.detail==='string'?e.response.data.detail:e.message
export default function HistoricalData(){
 const [rows,R]=useState([]),[detail,D]=useState(null),[error,E]=useState(''),[busy,B]=useState(''),[file,F]=useState(null),[preview,P]=useState(''),[native,N]=useState(false)
 const [parquet,Q]=useState(null)
 const refresh=()=>api.get('/api/history/datasets').then(r=>R(r.data.datasets))
 useEffect(()=>{refresh().catch(e=>E(err(e)))},[])
 async function act(fn){E('');try{await fn()}catch(e){E(err(e))}}
 async function select(f,n=false){
  if(!f)return;F(null);Q(null);N(n);P('')
  if(/\.parquet$/i.test(f.name)){
   const original=f;B('Decoding Parquet…')
   const w=new Worker(new URL('../services/parquet.worker.js',import.meta.url),{type:'module'})
   let timer
   try{const result=await new Promise((resolve,reject)=>{timer=setTimeout(()=>reject(Error('Parquet decoding timed out')),30000);w.onmessage=e=>e.data.error?reject(Error(e.data.error)):resolve(e.data);w.onerror=()=>reject(Error('Could not decode this Parquet file'));w.postMessage(f)})
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await original.arrayBuffer())),v=>v.toString(16).padStart(2,'0')).join('')
    Q({name:original.name,sha256:hash,utc:result.utc});f=result.file
   }finally{clearTimeout(timer);w.terminate();B('')}
  }
  P((await f.slice(0,4096).text()).split(/\r?\n/).slice(0,7).join('\n'));F(f)
 }
 async function fetchHistory(e){e.preventDefault();const params=Object.fromEntries(new FormData(e.target));B('Reading broker history…');try{const r=await api.get('/api/history/mt5',{params,responseType:'text',timeout:130000});await select(new File([r.data],'GOLD-'+params.frame+'.csv'),params.frame)}catch(e){E(err(e))}finally{B('')}}
 async function save(e){e.preventDefault();const v=Object.fromEntries(new FormData(e.target)),spec={name:'GOLD'}
 for(const k of contract)spec[k]=Number(v[k])
 const frame=native||v.frame
 const cfg={dataset:{broker:native?'XMGlobal-MT5 2':v.broker,symbol:'GOLD',frame,zone:native?(frame==='tick'?'UTC':'Europe/Nicosia'):v.zone,as_of:v.end,synthetic:v.kind==='synthetic'},symbol_spec:spec,price_basis:frame==='tick'?'mid':v.basis,account_currency:v.currency,start:v.start,validation_start:v.validation_start,split:v.split,end:v.end,train_days:1,fold_days:1,initial_balance:+v.balance,min_risk_reward:+v.rr,risk_percent:+v.risk,spread_pips:+v.spread,slippage_pips:+v.slippage,commission_per_lot:+v.commission,cost_stress_multiplier:2,execution_delay_seconds:0,swap_enabled:false,sessions:['london','new_york']}
<<<<<<< HEAD
 const columns=Object.fromEntries(Object.entries(v).filter(([k,value])=>k.startsWith('column:')&&value.trim()).map(([k,value])=>[k.slice(7),value.trim()]))
 if(Object.keys(columns).length)cfg.dataset.columns=columns
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
 if(parquet){cfg.original_parquet={sha256:parquet.sha256};if(parquet.utc&&v.zone!=='UTC'){E('This Parquet timestamp is UTC-adjusted. Declare UTC.');return}}
 if(native)cfg.aggregation_zone='Europe/Nicosia'
 B('Validating import…');try{await api.put('/api/history/datasets/'+encodeURIComponent(v.id),new Blob([JSON.stringify(cfg),'\n',file]),{timeout:120000,onUploadProgress:p=>B(p.total?'Uploading '+Math.round(100*p.loaded/p.total)+'%':'Uploading…')});await refresh();F(null);P('');D({imported:v.id})}catch(e){E(err(e))}finally{B('')}}
 const contract=['point','digits','pip_size','tick_size','tick_value','contract_size','volume_min','volume_max','volume_step','stops_level','freeze_level','margin_per_lot','swap_long','swap_short']
 return <main className="page"><h1>Historical Data</h1><p>Store a reviewed version of GOLD prices. Coverage gaps are preserved.</p>{error&&<p role="alert">{error}</p>}
 <details className="card"><summary>Fetch GOLD from MT5</summary><form onSubmit={fetchHistory}><p>Windows · configured XM DEMO terminal · AutoTrading OFF. Range ends are exclusive.</p><label>Frame <select name="frame">{['m1','m5','m15','m30','h1','h4','tick'].map(x=><option key={x}>{x}</option>)}</select></label>{['start','end'].map(x=><label key={x}>{x} UTC <input name={x} required placeholder="2025-01-01T00:00:00Z"/></label>)}<button disabled={!!busy}>Fetch prices</button></form></details>
<<<<<<< HEAD
 <section className="card"><h2>Import CSV or Parquet</h2><label>Choose price file <input type="file" disabled={!!busy} accept=".csv,.tsv,.parquet" onChange={e=>act(()=>select(e.target.files[0]))}/></label>{file&&<form onSubmit={save}><h3>{file.name} · {file.size} bytes</h3>{parquet&&<p>Decoded from {parquet.name} · original SHA-256 {parquet.sha256} · {parquet.utc?"Declare UTC for this adjusted timestamp":"Declare the source timezone"}</p>}<pre>{preview}</pre><details><summary>Map source columns</summary><p>Standard MT5 headers are detected automatically. For custom headers, enter their names exactly as shown above. A separate date column is optional. Spread columns are retained; OHLC simulations use the declared spread assumption.</p><div className="grid grid-4">{['time','date','open','high','low','close','bid','ask','tick_volume','spread'].map(k=><label key={k}>{k==='time'?'Timestamp or time':k.replaceAll('_',' ')}<input name={'column:'+k} maxLength={128} placeholder="Automatic"/></label>)}</div></details><div className="grid grid-4">{['id','broker','zone','currency','start','validation_start','split','end'].map(x=><label key={x}>{x} <input name={x} required defaultValue={x==='broker'&&native?'XMGlobal-MT5 2':x==='zone'&&native?'UTC':''} placeholder={['start','split','end','validation_start'].includes(x)?'UTC ISO timestamp':x==='zone'?'IANA timezone':undefined}/></label>)}
=======
 <section className="card"><h2>Import CSV or Parquet</h2><label>Choose price file <input type="file" disabled={!!busy} accept=".csv,.tsv,.parquet" onChange={e=>act(()=>select(e.target.files[0]))}/></label>{file&&<form onSubmit={save}><h3>{file.name} · {file.size} bytes</h3>{parquet&&<p>Decoded from {parquet.name} · original SHA-256 {parquet.sha256} · {parquet.utc?"Declare UTC for this adjusted timestamp":"Declare the source timezone"}</p>}<pre>{preview}</pre><div className="grid grid-4">{['id','broker','zone','currency','start','validation_start','split','end'].map(x=><label key={x}>{x} <input name={x} required defaultValue={x==='broker'&&native?'XMGlobal-MT5 2':x==='zone'&&native?'UTC':''} placeholder={['start','split','end','validation_start'].includes(x)?'UTC ISO timestamp':x==='zone'?'IANA timezone':undefined}/></label>)}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
 <label>Origin<select name="kind" required><option value="">Choose…</option><option>historical</option><option>synthetic</option></select></label><label>Frame<select name="frame" defaultValue={native||''} required><option value="">Choose…</option>{['tick','m1','m5','m15','m30','h1','h4'].map(x=><option key={x}>{x}</option>)}</select></label><label>OHLC basis (ticks use recorded bid/ask)<select required name="basis"><option value="">Choose…</option><option>bid</option><option>mid</option></select></label>
 {[...contract,'balance','risk','rr','spread','slippage','commission'].map(x=><label key={x}>{x.replaceAll('_',' ')} <input required type="number" step="any" name={x}/></label>)}</div><p>Financing disabled in this import form. Use the reviewed profile import for weighted broker rollovers.</p><button disabled={!!busy}>Validate and save</button></form>}</section>
 <DatasetImport refresh={refresh} onError={E}/><p role="status">{busy}</p><section className="card"><h2>Dataset library</h2>{!rows.length&&<p>No historical datasets yet.</p>}{rows.map(r=><article key={r.id}><h3>{r.id}</h3><p>{r.symbol} · {r.frame} · {r.synthetic?'Synthetic':'Historical'} · {r.quality?.closed??'Unknown'} completed bars · {r.price_basis} · {r.zone} · {r.bytes} bytes · {r.source}</p><Link to={'/backtesting?dataset='+encodeURIComponent(r.id)}>Use in backtest</Link> {['preview','validate','download','rename','delete'].map(op=><button key={op} onClick={()=>act(async()=>{
 let url='/api/history/datasets/'+encodeURIComponent(r.id)
 if(op==='rename'){let name=prompt('New version ID');if(name)await api.patch(url,null,{params:{name}})}
 else if(op==='delete'){if(confirm('Delete '+r.id+'? Reports are retained.'))await api.delete(url)}
 else if(op==='download'){let res=await api.get(url+'/download',{responseType:'blob'});let a=document.createElement('a');a.href=URL.createObjectURL(res.data);a.download=r.id+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
 else D((await api.get(url+'/'+op)).data);await refresh()
<<<<<<< HEAD
 })}>{op}</button>)}</article>)}</section>{detail&&<section className="card"><h2>Dataset details</h2><Facts value={detail}/></section>}</main>
=======
 })}>{op}</button>)}</article>)}</section>{detail&&<section className="card"><h2>Dataset details</h2><pre>{JSON.stringify(detail,null,2)}</pre></section>}</main>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
}
