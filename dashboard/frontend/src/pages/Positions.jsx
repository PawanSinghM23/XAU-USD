import {TicketAudit} from '../components/Operator'
import React, { useState, useEffect } from 'react'
import { useLiveUpdate } from '../hooks/useLiveUpdate'
import { api } from '../services/api'
import { formatCurrency, formatNumber, formatDateTime, formatDuration } from '../utils/format'
import { X, AlertTriangle } from 'lucide-react'

function PendingOrders(){
 const [data,D]=useState(null),[busy,B]=useState(false),[msg,M]=useState('')
 async function load(){try{D((await api.get('/api/monitor/activity')).data)}catch{D(null)}}
 useEffect(()=>{load()},[])
 async function cancel(row){if(!confirm('Cancel owned pending order '+row.ticket+'?'))return;B(true)
 try{const {data}=await api.post('/api/operator/pending/'+row.ticket+'/cancel',{key:crypto.randomUUID(),price:row.price_open,volume:row.volume});M(data.status+' · '+data.result.reason)}catch{M('No confirmation. Check the journal before further action.')}finally{await load();B(false)}}
 return <section className="card"><h2>Pending orders</h2><button onClick={load}>Refresh pending orders</button>
 {!data?.pending?<p>Broker order snapshot unavailable.</p>:data.pending.length===0?<p>No owned pending orders.</p>:data.pending.map(o=><p key={o.ticket}>{o.ticket} · {o.symbol} · {o.type} · {o.volume} lots @ {o.price_open} <button disabled={!data.can_cancel||busy} onClick={()=>cancel(o)}>Cancel order</button></p>)}
 <p role="status">{msg}</p></section>
}

export default function Positions() {
  const [positions, setPositions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [closingTicket, setClosingTicket] = useState(null)

  const liveData = useLiveUpdate()

    const fetchPositions = async () => {
      try {
        const res = await api.get('/api/positions')
        setPositions(res.data.positions)
        setError(null)
      } catch (err) {
        setError('Failed to load positions')
      } finally {
        setLoading(false)
      }
    }

  useEffect(() => {
    fetchPositions()
    const interval = setInterval(fetchPositions, 5000)
    return () => clearInterval(interval)
  }, [])

  // Merge live data
  const displayPositions = liveData.positions === null ? [] : positions

  const manage = async (pos,form,override) => {
    const action=override||form.elements.action.value
    const value=['partial','sl','tp'].includes(action)?Number(form.elements.amount.value):null
    if(value!==null&&!(value>0)){alert('Enter a positive quantity or price.');return}
    if(!window.confirm('Apply '+action+' to owned ticket '+pos.ticket+(value===null?'':' at '+value)+'?'))return
    setClosingTicket(pos.ticket)
    try{
      const {data}=await api.post('/api/control/manage/'+pos.ticket,{identifier:pos.identifier,volume:pos.volume,sl:pos.sl,tp:pos.tp,action,value})
      if(!data.success)alert('Management status: '+data.status+'. Check the terminal and journal.')
    }catch(e){alert(e.response?.data?.detail||'Outcome unavailable; reconcile with the terminal.')}
    finally{await fetchPositions();setClosingTicket(null)}
  }
  if (loading) return <div className="loading">Loading positions...</div>
  if (liveData.positions === null) return <><h1>Positions</h1><p>Broker position snapshot unavailable.</p><PendingOrders/></>
  if (error) return <><p role="alert">{error}</p><PendingOrders/></>

  return (
    <div className="page">
      <div className="page-header">
        <h1>Open Positions</h1>
        <button onClick={fetchPositions}>Refresh positions</button>
      </div>

      <PendingOrders/>
      {displayPositions.length === 0 ? (
        <div className="card empty-state">
          <AlertTriangle size={48} style={{ color: 'var(--text-muted)', marginBottom: '16px' }} />
          <h3>No Open Positions</h3>
          <p>Positions will appear here when trades are opened.</p>
        </div>
      ) : (
        <div className="card">
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Ticket / position ID</th>
                  <th>Direction</th>
                  <th>Volume</th>
                  <th>Entry</th>
                  <th>Current</th>
                  <th>SL</th>
                  <th>TP</th>
                  <th>P/L</th>
                  <th>R-Mult</th>
                  <th>Strategy</th>
                  <th>Duration</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {displayPositions.map(pos => (
                  <tr key={pos.ticket}>
                    <td className="mono">{pos.ticket} / {pos.identifier??"Unavailable"}</td>
                    <td>
                      <span className={`badge ${pos.direction === 'BUY' ? 'badge-green' : 'badge-red'}`}>
                        {pos.direction}
                      </span>
                    </td>
                    <td className="mono">{pos.volume}</td>
                    <td className="mono">{pos.entry.toFixed(5)}</td>
                    <td className="mono">{pos.current.toFixed(5)}</td>
                    <td className="mono">{pos.sl?.toFixed(5) || 'N/A'}</td>
                    <td className="mono">{pos.tp?.toFixed(5) || 'N/A'}</td>
                    <td className="mono" style={{ color: pos.profit >= 0 ? 'var(--accent-green)' : 'var(--accent-red)' }}>
                      {pos.profit >= 0 ? '+' : ''}{formatCurrency(pos.profit)}
                    </td>
                    <td className="mono" style={{ color: pos.r_multiple >= 0 ? 'var(--accent-green)' : 'var(--accent-red)' }}>
                      {pos.r_multiple >= 0 ? '+' : ''}{pos.r_multiple?.toFixed(2)??'N/A'}R
                    </td>
                    <td><span className="badge badge-blue">{pos.strategy || 'N/A'}</span></td>
                    <td className="mono">{formatDuration(pos.duration_hours)}</td>
                    <td><TicketAudit ticket={pos.ticket}/><p>{pos.symbol} · Open {formatDateTime(pos.entry_time)} · Snapshot {formatDateTime(pos.observed_at)}</p>{!pos.manageable&&<p>Current account, trading grant or tracked ownership unavailable.</p>}<details><summary>Manage</summary><form onSubmit={e=>{e.preventDefault();manage(pos,e.currentTarget)}}>
                      <label>Action <select name="action"><option value="partial">Partial close (lots)</option><option value="sl">Tighten stop (price)</option><option value="tp">Set target (price)</option><option value="break_even">Apply break-even rule</option><option value="trailing">Apply trailing rule</option></select></label>
                      <label>Lots or price <input name="amount" type="number" step="any" /></label>
                      <button disabled={!pos.manageable||!!closingTicket}>Apply</button></form></details>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => manage(pos,null,"close")}
                        disabled={!pos.manageable||!!closingTicket}
                        style={{ padding: '6px 12px', fontSize: '12px' }}
                      >
                        {closingTicket === pos.ticket ? 'Closing...' : 'Close'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}