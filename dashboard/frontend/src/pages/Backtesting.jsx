<<<<<<< HEAD
import {compareLedger} from '../utils/replay.mjs'
import { Facts, RejectedPlans } from '../components/ResearchDetails'
=======
import DatasetImport from './DatasetImport'
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import React, { useEffect, useState } from 'react'
import createPlot from 'react-plotly.js/factory'
import Plotly from 'plotly.js/lib/core'
import scatter from 'plotly.js/lib/scatter'
import bar from 'plotly.js/lib/bar'
import histogram from 'plotly.js/lib/histogram'
import { api } from '../services/api'

Plotly.register([scatter, bar, histogram])
const Plot = createPlot(Plotly)
<<<<<<< HEAD

=======
const strategies=['liquidity_sweep_fvg','liquidity_sweep_choch','bos_order_block','choch_order_block','displacement_fvg','liquidity_sweep_ob_fvg']
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
const fields={start:'Development start (UTC)',validation_start:'Forward start (UTC)',split:'Holdout start (UTC)',end:'End exclusive (UTC)',initial_balance:'Starting balance',risk_percent:'Risk per trade (%)',min_risk_reward:'Minimum reward/risk',spread_pips:'Spread (pips)',slippage_pips:'Slippage (pips)',commission_per_lot:'Commission per lot',cost_stress_multiplier:'Stress multiplier',execution_delay_seconds:'Signal delay (seconds)'}
const num=v=>typeof v==='number' && Number.isFinite(v) ? v.toLocaleString(undefined,{maximumFractionDigits:3}) : '—'
const utc=v=>v!=null && Number.isFinite(new Date(v).getTime()) ? new Date(v).toISOString() : '—'
const title=s=>s.replaceAll('_',' ')
const message=e=>typeof e.response?.data?.detail==='string'?e.response.data.detail:e.message
async function download(url,name){
  const {data}=await api.get(url,{responseType:'blob'})
  const a=document.createElement('a');a.href=URL.createObjectURL(data);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
const measures=r=>({'CAGR (%) · ≥1 year':r.metrics.cagr_percent,'Sampled drawdown duration (h)':r.metrics.sampled_drawdown_duration_hours,'Peak sampled positions':r.metrics.peak_sampled_open_positions,'Initial capital':r.final_balance-r.metrics.net_profit,'Final balance':r.final_balance,'Average net R':r.metrics.average_net_r,'Median net R':r.metrics.median_net_r,'Average holding hours':r.metrics.avg_holding_hours,'Sharpe':r.metrics.sharpe_ratio,'Sortino':r.metrics.sortino_ratio,'Recovery factor':r.metrics.recovery_factor,'Gross profit':r.metrics.gross_profit,'Gross loss':r.metrics.gross_loss,'Net return (%)':r.metrics.net_return_pct,'Net profit':r.metrics.net_profit,'Trades':r.ledger.length,'Win rate (%)':r.ledger.length?r.metrics.win_rate:null,'Profit factor (after costs)':r.metrics.profit_factor_after_costs,'Max closed drawdown (%)':r.metrics.max_drawdown_pct,'Max closed drawdown':r.metrics.max_drawdown,'Marked drawdown':r.marked_drawdown,'Expectancy':r.ledger.length?r.metrics.expectancy:null,'Average net / trade':r.ledger.length?r.metrics.net_profit/r.ledger.length:null})
function Charts({run}) {
  const [kind,choose]=useState('Closed equity')
  const m=run.metrics,ledger=run.ledger,curve=m.equity_curve||[]
  const pairs=obj=>({type:'bar',x:Object.keys(obj),y:Object.values(obj)})
  const groups=key=>ledger.reduce((map,t)=>({...map,[t[key]]:(map[t[key]]||0)+t.net_profit}),{})
  const obs=run.observations||[]
  const traces=['balance','equity'].map(k=>({name:k,type:'scatter',mode:'lines',x:obs.map(o=>o.time),y:obs.map(o=>o[k])}))
  const charts={'Balance and marked equity':traces,'Cumulative return (%)':{type:'scatter',x:obs.map(o=>o.time),y:obs.map(o=>100*(o.equity/(run.final_balance-m.net_profit)-1))},'Open positions':{type:'scatter',x:obs.map(o=>o.time),y:obs.map(o=>o.positions)},'Closed equity':{type:'scatter',mode:'lines',x:curve.map(p=>p.date),y:curve.map(p=>p.equity)},
    'Closed drawdown (%)':{type:'scatter',mode:'lines',x:curve.map(p=>p.date),y:curve.map(p=>p.drawdown_pct)},
    'Yearly return (%)':pairs(m.yearly_returns||{}),'Monthly return (%)':pairs(m.monthly_returns||{}),'Daily return (%)':pairs(m.daily_returns||{}),
    'Trade P&L distribution':{type:'histogram',x:ledger.map(t=>t.net_profit)},
    'Win / loss counts':pairs({Win:m.winning_trades,Loss:m.losing_trades,Flat:m.breakeven_trades}),
    'Strategy net P&L':pairs(groups('strategy')),'Direction net P&L':pairs(groups('direction')),'Regime net P&L':pairs(m.net_by_entry_regime||{}),'Session net P&L':pairs(m.net_by_entry_session||{}),
    'Cost attribution':pairs(m.costs||{}),'Net R distribution':{type:'histogram',x:ledger.map(t=>t.net_r)},'Holding hours':{type:'histogram',x:ledger.map(t=>(Date.parse(t.exit_time)-Date.parse(t.entry_time))/3600000)}}
  return <section id="analytics" className="card"><h3>Performance chart</h3><label>Series <select value={kind} onChange={e=>choose(e.target.value)}>{Object.keys(charts).map(k=><option key={k}>{k}</option>)}</select></label>
<<<<<<< HEAD
    {(ledger.length||(['Balance and marked equity','Cumulative return (%)','Open positions'].includes(kind)&&obs.length))?<Plot data={Array.isArray(charts[kind])?charts[kind]:[charts[kind]]} layout={{title:{text:kind},height:360,autosize:true,margin:{l:60,t:45,r:20,b:65}}} style={{width:'100%'}} useResizeHandler config={{responsive:true,displaylogo:false,modeBarButtonsToRemove:['sendChartToCloud']}}/>:<p>No executions in this sample.</p>}</section>
=======
    {ledger.length?<Plot data={Array.isArray(charts[kind])?charts[kind]:[charts[kind]]} layout={{title:{text:kind},height:360,autosize:true,margin:{l:60,t:45,r:20,b:65}}} style={{width:'100%'}} useResizeHandler config={{responsive:true,displaylogo:false,modeBarButtonsToRemove:['sendChartToCloud']}}/>:<p>No executions in this sample.</p>}</section>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
}
const ledgerColumns=[
  ['Ticket',t=>t.ticket],['Entry UTC',t=>Date.parse(t.entry_time)],['Exit UTC',t=>Date.parse(t.exit_time)],
  ['Side',t=>t.direction],['Strategy',t=>t.strategy],['Entry',t=>t.entry_price],['Exit',t=>t.exit_price],
  ['SL',t=>t.sl],['TP',t=>t.tp],['Lots',t=>t.volume],['Gross',t=>t.gross_profit],
  ['Initial risk',t=>t.initial_risk],['Spread',t=>t.costs?.spread],['Net R',t=>t.net_r],['Commission',t=>t.costs?.commission],['Swap',t=>t.costs?.swap],['Slippage',t=>t.costs?.slippage],
  ['Net',t=>t.net_profit],['Hours',t=>(Date.parse(t.exit_time)-Date.parse(t.entry_time))/3600000],['Reason',t=>t.exit_reason]]
<<<<<<< HEAD
=======
function compareLedger(a,b,read,ascending){
  const x=read(a),y=read(b)
  const missing=v=>v==null || (typeof v==='number'&&!Number.isFinite(v))
  if(missing(x)||missing(y))return Number(missing(x))-Number(missing(y))
  const delta=typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y))
  return ascending?delta:-delta
}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
function Ledger({run}){
  const [side,S]=useState(''),[strat,T]=useState(''),[outcome,O]=useState(''),[start,A]=useState(''),[end,B]=useState(''),[page,P]=useState(0),[ticket,inspect]=useState(null)
  const [search,find]=useState("")
  const [order,sort]=useState({index:1,ascending:true})
  const rows=run.ledger.filter(t=>(!search||[t.ticket,t.strategy,t.direction,t.exit_reason].join(" ").toLowerCase().includes(search.toLowerCase()))&&(!side||side===t.direction)&&(!strat||strat===t.strategy)&&(!outcome||(t.net_profit>0?'Win':t.net_profit<0?'Loss':'Flat')===outcome)&&(!start||utc(t.entry_time).slice(0,10)>=start)&&(!end||utc(t.entry_time).slice(0,10)<=end))
  rows.sort((a,b)=>compareLedger(a,b,ledgerColumns[order.index][1],order.ascending))
  const visible=Math.min(page,Math.max(0,Math.ceil(rows.length/30)-1))
  const selector=(name,items,value,set)=><label>{name} <select value={value} onChange={e=>{set(e.target.value);P(0);inspect(null)}}><option value="">All</option>{items.map(k=><option key={k}>{k}</option>)}</select></label>
  return <section id="ledger" className="card"><h3>Trade ledger · {rows.length} matching</h3>
    <label>Find trade <input value={search} onChange={e=>{find(e.target.value);P(0)}}/></label><button disabled={!rows.length} onClick={()=>{const cols=['ticket','strategy','direction','entry_time','exit_time','entry_price','exit_price','volume','net_profit','net_r','exit_reason'];const csv=[cols,...rows.map(t=>cols.map(k=>t[k]??''))].map(a=>a.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n');const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));link.download='filtered-trades.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)}}>Export filtered trades</button>
    {selector('Direction',['BUY','SELL'],side,S)} {selector('Strategy',run.strategies,strat,T)} {selector('Outcome',['Win','Loss','Flat'],outcome,O)}
    <label> From UTC <input type="date" value={start} onChange={e=>A(e.target.value)}/></label><label> Through UTC <input type="date" value={end} onChange={e=>B(e.target.value)}/></label>
    <div className="table-container"><table><thead><tr>{ledgerColumns.map(([label],index)=><th key={label} aria-sort={order.index===index?(order.ascending?'ascending':'descending'):'none'}><button type="button" className="btn" onClick={()=>{sort({index,ascending:index!==order.index||!order.ascending});P(0)}}>{label}{order.index===index?(order.ascending?' ↑':' ↓'):''}</button></th>)}</tr></thead>
    <tbody>{rows.slice(visible*30,(visible+1)*30).map(t=><tr key={t.ticket}><td><button className="btn" onClick={()=>inspect(t)}>{t.ticket}</button></td>{ledgerColumns.slice(1).map(([label,read])=>{const v=read(t);return <td key={label}>{label.endsWith(' UTC')?utc(v):typeof v==='string'?v:num(v)}</td>})}</tr>)}</tbody></table></div>
    <button className="btn" disabled={!visible} onClick={()=>P(visible-1)}>Previous</button> <button className="btn" disabled={(visible+1)*30>=rows.length} onClick={()=>P(visible+1)}>Next</button>
    {ticket&&<details open><summary>Execution history · {ticket.ticket}</summary><pre style={{overflow:'auto'}}>{JSON.stringify({...ticket,plan_history:ticket.plan_key?run.decisions.filter(d=>d.key===ticket.plan_key):null},null,2)}</pre></details>}</section>
}
function Study({name,onPin,onError}){
  const [doc,D]=useState(null),[index,I]=useState(0)
  useEffect(()=>{let active=true;D(null);I(0);api.get('/api/replays/'+encodeURIComponent(name)+'/report.json').then(r=>{if(active){if(!r.data?.runs?.length)throw Error('No stored runs in report');D(r.data)}}).catch(e=>active&&onError(message(e)));return()=>{active=false}},[name,onError])
  if(!doc)return <p>Loading stored study…</p>
  const r=doc.runs[index]
  return <><section className="card"><h2>{doc.data.symbol} · {doc.data.source_frame} replay</h2><p>{doc.data.synthetic===true?'Synthetic input':doc.data.synthetic===false?'Imported history':'Origin not recorded'} · {doc.data.closed} completed bars · {doc.data.missing_grid_slots} missing grid slots</p><p>Declared source: {doc.data.broker || 'Not recorded'} · Source clock: {doc.data.timezone || 'Not recorded'} · Cutoff UTC: {utc(doc.data.as_of)}</p>
    <p>{doc.data.source_frame==='tick'?'Observed tick sequence; recorded quotes do not establish executable volume.':'Bar replay; the order of prices within a candle is unknown.'} Grid gaps can include scheduled closures.</p>
    <p>Source basis: {doc.parameters?.price_basis} · {r.assumptions?.spread_model} · Cost multiplier: {r.assumptions?.stress_multiplier ?? "not recorded"}. Session overlaps form separate buckets; each trade counts once.</p>
    <label>Evaluation <select value={index} onChange={e=>I(+e.target.value)}>{doc.runs.map((q,i)=><option key={i} value={i}>{q.label} · {q.strategies.map(title).join(', ')}</option>)}</select></label> <button className="btn" onClick={()=>onPin({name,index,r,source:doc.data.sha256,capital:doc.parameters.initial_balance,settings:{parameters:doc.parameters,limits:r.limits,config:doc.resolved_config}})}>Pin to comparison</button>
    <div className="grid grid-4">{Object.entries(measures(r)).map(([k,v])=><div key={k}><p>{k}</p><b>{num(v)}</b></div>)}</div>
    <details><summary>Reproduction inputs and cost model</summary><pre style={{overflow:'auto'}}>{JSON.stringify({dataset:doc.data,run_id:doc.run_id,release:doc.release_sha256,parameters:doc.parameters,assumptions:r.assumptions},null,2)}</pre></details>
    <p>Sample: {r.ledger.length} closed trades in this evaluation. Compare forward and holdout periods before drawing conclusions.</p><h3 id="exports">Reports</h3>
    {['report.json' ,'summary.csv','ledger.csv',...(doc.summary_html?['summary.html']:[]),...(doc.summary_pdf?['summary.pdf']:[])].map(f=><button key={f} className="btn" onClick={()=>download('/api/replays/'+encodeURIComponent(name)+'/'+f,f).catch(e=>onError(message(e)))}>{f}</button>)} <button className="btn" onClick={()=>window.print()}>Print / save PDF</button>
  </section><details className="card"><summary>Plan decisions and rejection reasons · {r.decisions?.length||0}</summary>
    <p>Most recent 100 decisions in this evaluation. The JSON export contains the full history.</p>
<<<<<<< HEAD
    <ol>{(r.decisions||[]).slice(-100).map((d,i)=><li key={i}><details><summary>{utc(d.time)} · {d.state} · {d.reason}</summary><pre>{JSON.stringify(r.decisions.filter(v=>v.key===d.key),null,2)}</pre></details></li>)}</ol></details><RejectedPlans key={name+index} events={r.decisions}/><Charts run={r}/><Ledger key={name+index} run={r}/></>
}
export default function Backtesting(){
  const [sets,S]=useState([]),[catalog,C]=useState([]),[legacy,L]=useState([]),[saved,Q]=useState(null),[id,D]=useState(''),[form,F]=useState({}),[selected,T]=useState([]),[job,J]=useState(null),[study,V]=useState(''),[pins,P]=useState([]),[error,E]=useState(''),[busy,W]=useState(false)
  const [step,setStep]=useState(location.search?1:0),[controls,setControls]=useState(null),[jobs,setJobs]=useState([])
  useEffect(()=>{api.get('/api/history/controls').then(r=>setControls(r.data)).catch(e=>E(message(e)))},[])
  const strategies=controls?.strategies??[]
  const pick=(key,items)=>{const dataset=items.find(d=>d.id===key);D(key);T(dataset?.strategies || dataset?.available_strategies || []);F({simulation_mode:"both",expected_data_sha256:dataset?.quality?.sha256,limits:{},...dataset?.defaults,...dataset?.financing,max_positions:dataset?.max_positions??null,risk_sensitivity:!!dataset?.risk_sensitivity})}
=======
    <ol>{(r.decisions||[]).slice(-100).map((d,i)=><li key={i}><details><summary>{utc(d.time)} · {d.state} · {d.reason}</summary><pre>{JSON.stringify(r.decisions.filter(v=>v.key===d.key),null,2)}</pre></details></li>)}</ol></details><Charts run={r}/><Ledger key={name+index} run={r}/></>
}
export default function Backtesting(){
  const [sets,S]=useState([]),[catalog,C]=useState([]),[legacy,L]=useState([]),[saved,Q]=useState(null),[id,D]=useState(''),[form,F]=useState({}),[selected,T]=useState(strategies),[job,J]=useState(null),[study,V]=useState(''),[pins,P]=useState([]),[error,E]=useState(''),[busy,W]=useState(false)
  const [step,setStep]=useState(location.search?1:0),[controls,setControls]=useState(null),[jobs,setJobs]=useState([])
  useEffect(()=>{api.get('/api/history/controls').then(r=>setControls(r.data)).catch(e=>E(message(e)))},[])
  const pick=(key,items)=>{const dataset=items.find(d=>d.id===key);D(key);T(dataset?.strategies || strategies);F({simulation_mode:"both",limits:{},...dataset?.defaults,...dataset?.financing,max_positions:dataset?.max_positions??null,risk_sensitivity:!!dataset?.risk_sensitivity})}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
  useEffect(()=>{let live=true,timer,seen
    api.get('/api/history/datasets').then(({data})=>{if(live){S(data.datasets);if(data.datasets.length)pick(data.datasets.find(x=>x.id===new URLSearchParams(location.search).get("dataset"))?.id||data.datasets[0].id,data.datasets)}}).catch(e=>live&&E(message(e)))
    api.get('/api/backtests').then(r=>live&&L(r.data.reports)).catch(e=>live&&E(message(e)))
    async function poll(){try{const {data}=await api.get('/api/history/job');if(!live)return;J(data);const key=data.state+data.id;if(seen!==key){const h=await api.get("/api/history/jobs");if(live)setJobs(h.data);const list=await api.get('/api/replays');if(live){C(list.data.reports);if(data.state==='completed')V(data.id);seen=key}}}catch(e){if(live)E(message(e))}finally{if(live)timer=setTimeout(poll,2500)}}poll();return()=>{live=false;clearTimeout(timer)}
  },[])
  async function refresh(preferred){const {data}=await api.get("/api/history/datasets"); S(data.datasets);pick(preferred || data.datasets[0]?.id || "", data.datasets)}
  const current=sets.find(d=>d.id===id)
  const active=job?.state==='running'||job?.state==='cancelling'
  async function submit(e){e.preventDefault();W(true);E('');try{const {data}=await api.post('/api/history/job',{dataset:id,strategies:selected,...form});J(data);setStep(0)}catch(e){E(message(e))}finally{W(false)}}
  return <main className="page"><h1>Historical testing</h1><p>Replay imported prices against the shared strategy engine. Simulated results do not establish future profitability.</p>
    {error&&<div role="alert" className="card">{error} <button onClick={()=>E('')}>Dismiss</button></div>}
<<<<<<< HEAD
    <nav className="card"><a href="#configure" onClick={()=>setStep(1)}>New Backtest</a> · <a href="/historical-data">Historical Data</a> · <a href="#jobs">Running Jobs</a> · <a href="#results">Completed Runs</a> {study&&<>· <a href="#analytics">Performance Analytics</a> · <a href="#ledger">Trade Ledger</a> · <a href="#rejections">Rejected Plans</a> · <a href="#exports">Reports</a></>} {pins.length>0&&<a href="#compare">Strategy Comparison</a>}</nav>
    <p>{sets.length} datasets · {sets.filter(d=>d.quality).length} with saved validation · {catalog.length} completed studies · {active?1:0} running · {jobs.filter(j=>j.state==="failed").length} failed in recent job history</p>
    <section className="card" id="configure"><h2>New Backtest</h2>{!sets.length?<p>No historical datasets yet. <a href="/historical-data">Import or fetch GOLD data</a> to begin.</p>:!step?<button className="btn btn-primary" onClick={()=>setStep(1)}>New Backtest</button>:<form key={step} onSubmit={e=>{e.preventDefault();if(step<8)setStep(step+1);else submit(e)}}>
    <h3>Step {step} of 8 · {['Dataset','Strategies and accounts','Trading direction','Evaluation period','Capital','Risk limits','Execution costs','Review and run'][step-1]}</h3>
    {step===1&&<><label>Dataset <select value={id} onChange={e=>pick(e.target.value,sets)}>{sets.map(d=><option key={d.id}>{d.id}</option>)}</select></label><Facts value={{source:current?.source,timeframe:current?.frame,timezone:current?.zone,price_basis:current?.price_basis,quality:current?.quality}}/><details><summary>Reviewed contract</summary><Facts value={current?.spec}/></details><label><input type="checkbox" required/> I reviewed the source and data quality warnings</label></>}
    {step===2&&<><label>Account mode<select value={form.simulation_mode} onChange={e=>F({...form,simulation_mode:e.target.value})}><option value="both">Independent accounts and combined portfolio</option><option value="independent">Independent only</option><option value="portfolio">Shared portfolio only</option></select></label><fieldset><legend>Strategies</legend><button type="button" onClick={()=>T(strategies)}>Select all</button> <button type="button" onClick={()=>T([])}>Clear all</button>{strategies.map(s=><label key={s}><input type="checkbox" checked={selected.includes(s)} onChange={()=>T(selected.includes(s)?selected.filter(q=>q!==s):[...selected,s])}/>{title(s)} </label>)}</fieldset><details><summary>Deployment strategy parameters</summary><Facts value={controls?.smc}/></details></>}
=======
    <nav className="card"><a href="#configure" onClick={()=>setStep(1)}>New Backtest</a> · <a href="/historical-data">Historical Data</a> · <a href="#jobs">Running Jobs</a> · <a href="#results">Completed Runs</a> {study&&<>· <a href="#analytics">Performance Analytics</a> · <a href="#ledger">Trade Ledger</a> · <a href="#exports">Reports</a></>} {pins.length>0&&<a href="#compare">Strategy Comparison</a>}</nav>
    <p>{sets.length} datasets · {sets.filter(d=>d.quality).length} with saved validation · {catalog.length} completed studies · {active?1:0} running · {jobs.filter(j=>j.state==="failed").length} failed in recent job history</p>
    <section className="card" id="configure"><h2>New Backtest</h2>{!sets.length?<p>No historical datasets yet. <a href="/historical-data">Import or fetch GOLD data</a> to begin.</p>:!step?<button className="btn btn-primary" onClick={()=>setStep(1)}>New Backtest</button>:<form key={step} onSubmit={e=>{e.preventDefault();if(step<8)setStep(step+1);else submit(e)}}>
    <h3>Step {step} of 8 · {['Dataset','Strategies and accounts','Trading direction','Evaluation period','Capital','Risk limits','Execution costs','Review and run'][step-1]}</h3>
    {step===1&&<><label>Dataset <select value={id} onChange={e=>pick(e.target.value,sets)}>{sets.map(d=><option key={d.id}>{d.id}</option>)}</select></label><pre>{JSON.stringify({quality:current?.quality,contract:current?.spec,basis:current?.price_basis,size_bytes:current?.bytes,source:current?.source},null,2)}</pre><label><input type="checkbox" required/> I reviewed the source and data quality warnings</label></>}
    {step===2&&<><label>Account mode<select value={form.simulation_mode} onChange={e=>F({...form,simulation_mode:e.target.value})}><option value="both">Independent accounts and combined portfolio</option><option value="independent">Independent only</option><option value="portfolio">Shared portfolio only</option></select></label><fieldset><legend>Strategies</legend><button type="button" onClick={()=>T(strategies)}>Select all six</button>{strategies.map(s=><label key={s}><input type="checkbox" checked={selected.includes(s)} onChange={()=>T(selected.includes(s)?selected.filter(q=>q!==s):[...selected,s])}/>{title(s)} </label>)}</fieldset><details><summary>Deployment strategy parameters</summary><pre>{JSON.stringify(controls?.smc,null,2)}</pre></details></>}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    {step===3&&<label>Entry direction <select value={form.direction} onChange={e=>F({...form,direction:e.target.value})}>{['BOTH','BUY','SELL'].map(d=><option key={d}>{d}</option>)}</select></label>}
    <div className="grid grid-4">{Object.entries(fields).map(([k,label],i)=>((i<4?4:i===4?5:i<7?6:7)===step)&&<label key={k}>{label}<input required type={i<4?'text':'number'} step="any" value={form[k]??''} onChange={e=>F({...form,[k]:i<4||e.target.value===''?e.target.value:+e.target.value})}/></label>)}</div>
    {step===5&&<fieldset><legend>Margin model</legend><label><input type="checkbox" checked={!!form.linear_margin} onChange={e=>F({...form,linear_margin:e.target.checked?{leverage:1,quote_to_account:1}:null})}/> Apply leverage model with reviewed margin floor</label>{form.linear_margin&&['leverage','quote_to_account'].map(k=><label key={k}>{title(k)} <input required type="number" min="0.0000001" step="any" value={form.linear_margin[k]} onChange={e=>F({...form,linear_margin:{...form.linear_margin,[k]:+e.target.value}})}/></label>)}</fieldset>}
    {step===5&&<p>Currency: {current?.currency||"not recorded"}. Reviewed margin per lot: {current?.spec?.margin_per_lot}. Equity starts at the initial balance with no open positions. Currency and margin terms come from the reviewed dataset contract.</p>}
    {step===6&&<><div className="grid grid-4">{Object.entries(controls?.limits||{}).map(([k,v])=><label key={k}>{title(k)} <input required type="number" step="any" min={k==="min_free_margin_percent"?v:0} max={k==="min_free_margin_percent"?100:v} value={form.limits?.[k]??v} onChange={e=>F({...form,limits:{...form.limits,[k]:+e.target.value}})}/></label>)}<label>Maximum positions<input type="number" min="1" max={controls?.max_positions} value={form.max_positions??controls?.max_positions??''} onChange={e=>F({...form,max_positions:+e.target.value})}/></label></div><label><input type="checkbox" checked={form.risk_sensitivity} onChange={e=>F({...form,risk_sensitivity:e.target.checked})}/> Evaluate half-risk sizing</label></>}
    {step===7&&<fieldset><legend>Financing</legend><label><input type="checkbox" checked={!!form.swap_enabled} onChange={e=>F({...form,swap_enabled:e.target.checked,swap_weekday_weights:form.swap_weekday_weights||[0,0,0,0,0,0,0]})}/> Charge reviewed long/short swap at rollover</label>{form.swap_enabled&&['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map((d,i)=><label key={d}>{d} weight <input type="number" min="0" step="any" required value={form.swap_weekday_weights[i]} onChange={e=>F({...form,swap_weekday_weights:form.swap_weekday_weights.map((x,j)=>j===i?+e.target.value:x)})}/></label>)}</fieldset>}
    {step===7&&<p>OHLC uses an assumed spread. Tick replay uses recorded bid/ask; stress changes only unobserved costs.</p>}
<<<<<<< HEAD
    {step===8&&<Facts value={{dataset:id,strategies:selected,...form,effective_limits:{...controls?.limits,...form.limits}}}/>}
    <button type="button" onClick={()=>setStep(step-1)}>Back</button> <button className="btn btn-primary" disabled={busy||!selected.length||(step===8&&(!job||active))}>{step===8?'Run Backtest':'Continue'}</button></form>}</section>
    <section className="card" id="jobs"><h2>Jobs</h2>{active&&<><Facts value={job.progress}/>{job.progress?.total>0&&<progress aria-label="Completed evaluations" value={job.progress.completed} max={job.progress.total}/>}</>}{jobs.map(j=><p key={j.id}>{j.created} · {j.dataset} · {j.state} <button disabled={active||!sets.some(d=>d.id===j.dataset)} onClick={()=>{pick(j.dataset,sets);F(Object.fromEntries(Object.entries(j.configuration).filter(([k])=>Object.keys(fields).includes(k)||['direction','limits','simulation_mode','risk_sensitivity','max_positions','linear_margin','swap_enabled','swap_weekday_weights','expected_data_sha256'].includes(k))));T(j.configuration.strategies||strategies);setStep(1);location.hash='configure'}}>Reuse configuration</button></p>)}
=======
    {step===8&&<pre>{JSON.stringify({dataset:id,strategies:selected,...form,effective_limits:{...controls?.limits,...form.limits},quality:current?.quality},null,2)}</pre>}
    <button type="button" onClick={()=>setStep(step-1)}>Back</button> <button className="btn btn-primary" disabled={busy||!selected.length||(step===8&&(!job||active))}>{step===8?'Run Backtest':'Continue'}</button></form>}</section>
    <section className="card" id="jobs"><h2>Jobs</h2>{active&&<pre>{JSON.stringify(job.progress,null,2)}</pre>}{jobs.map(j=><p key={j.id}>{j.created} · {j.dataset} · {j.state} <button disabled={active||!sets.some(d=>d.id===j.dataset)} onClick={()=>{pick(j.dataset,sets);F(Object.fromEntries(Object.entries(j.configuration).filter(([k])=>Object.keys(fields).includes(k)||['direction','limits','simulation_mode','risk_sensitivity','max_positions','linear_margin','swap_enabled','swap_weekday_weights','expected_data_sha256'].includes(k))));T(j.configuration.strategies||strategies);setStep(1);location.hash='configure'}}>Reuse configuration</button></p>)}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    {job?.state!=='idle'&&job&&<p aria-live="polite">{job.dataset} · {job.state} {job.progress?.total?job.progress.completed+'/'+job.progress.total+' periods and strategy sets':''} {job.reason} {active&&<button className="btn" onClick={()=>api.delete('/api/history/job/'+job.id).then(r=>J(r.data)).catch(e=>E(message(e)))}>Cancel replay</button>}</p>}</section>
    <section id="results" className="card"><h2>Stored studies</h2><select aria-label="Select stored study" value={study} onChange={e=>V(e.target.value)}><option value="">Select a study</option>{catalog.map(n=><option key={n}>{n}</option>)}</select>{!catalog.length&&<p>No completed studies.</p>}</section>
    {study&&<Study key={study} name={study} onError={E} onPin={p=>P(ps=>[...ps.filter(x=>x.name!==p.name||x.index!==p.index),p].slice(-4))}/>}
    {!!pins.length&&<section id="compare" className="card"><h2>Compare evaluations</h2><div className="table-container"><table><thead><tr><th>Metric</th>{pins.map(p=><th key={p.name+p.index}>{p.name} · {p.r.label} · {p.r.strategies.join(', ')}<small>{p.r.start} – {p.r.end} · capital {p.capital} · dataset {p.source}</small></th>)}</tr></thead><tbody>{Object.keys(measures(pins[0].r)).map(k=><tr key={k}><th>{k}</th>{pins.map(p=><td key={p.name+p.index}>{num(measures(p.r)[k])}</td>)}</tr>)}<tr><th>Execution assumptions</th>{pins.map(p=><td key={p.name+p.index}><details><summary>Show</summary><pre>{JSON.stringify({costs:p.r.assumptions,...p.settings},null,2)}</pre></details></td>)}</tr></tbody></table></div><button className="btn" onClick={()=>P([])}>Clear comparison</button></section>}
    {!!legacy.length&&<section className="card"><h2>Earlier database reports</h2>{legacy.map(r=><button className="btn" key={r.id} onClick={()=>api.get('/api/backtests/'+r.id).then(v=>Q(v.data)).catch(e=>E(message(e)))}>Report {r.id}</button>)}{saved&&<pre style={{overflow:'auto'}}>{JSON.stringify(saved,null,2)}</pre>}</section>}
  </main>
}
