import {Review,ExportSelection,TicketAudit} from '../components/Operator'
import React, { useState, useEffect } from 'react'
import { api } from '../services/api'
import { formatCurrency, formatNumber, formatDateTime, formatDuration } from '../utils/format'
import { Search, Filter, Download } from 'lucide-react'

export default function History() {
  const [selected,S]=useState([])
  const [trades, setTrades] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [filters, setFilters] = useState({
    search: '',
    direction: '',
    strategy: '',
    exitReason: '',
    dateFrom: '',
    outcome: '',dateTo: ''
  })
  const [sortConfig, setSortConfig] = useState({ key: 'exit_time', direction: 'desc' })
  const [pagination, setPagination] = useState({ page: 1, pageSize: 50 })
<<<<<<< HEAD
  const [cursor,C]=useState(null),[batch,B]=useState(null),[more,M]=useState(false),[loadError,E]=useState('')
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
  const [strategies, setStrategies] = useState([])
  const [exitReasons, setExitReasons] = useState([])

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const prefs = await api.get('/api/operator/preferences')
        const res = await api.get('/api/history', { params: { limit: prefs.data.history_rows } })
<<<<<<< HEAD
        setTrades(res.data.trades);C(res.data.next_cursor);B(prefs.data.history_rows)
=======
        setTrades(res.data.trades)
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
        setError(null)

        // Extract unique strategies and exit reasons
        const uniqueStrategies = [...new Set(res.data.trades.map(t => t.strategy).filter(Boolean))]
        const uniqueExitReasons = [...new Set(res.data.trades.map(t => t.exit_reason).filter(Boolean))]
        setStrategies(uniqueStrategies)
        setExitReasons(uniqueExitReasons)
      } catch (err) {
        setError('Failed to load trade history')
      } finally {
        setLoading(false)
      }
    }

    fetchHistory()
  }, [])

<<<<<<< HEAD
  async function older(){
    M(true);E('')
    try{const {data}=await api.get('/api/history',{params:{before:cursor,limit:batch}})
      setTrades(t=>[...t,...data.trades]);C(data.next_cursor)
      setStrategies(items=>[...new Set([...items,...data.trades.map(t=>t.strategy).filter(Boolean)])])
      setExitReasons(items=>[...new Set([...items,...data.trades.map(t=>t.exit_reason).filter(Boolean)])])
    }catch{E('Could not load older journal records. Retry to continue.')}finally{M(false)}
  }

=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
  // Filter and sort trades
  const filteredTrades = trades.filter(trade => {
    if (filters.search) {
      const search = filters.search.toLowerCase()
      if (!trade.direction.toLowerCase().includes(search) &&
          !trade.strategy?.toLowerCase().includes(search) &&
          !trade.ticket.toString().includes(search)) {
        return false
      }
    }
    if(filters.outcome==="profit"&&trade.net_profit<=0||filters.outcome==="loss"&&trade.net_profit>=0)return false
    if (filters.direction && trade.direction !== filters.direction) return false
    if (filters.strategy && trade.strategy !== filters.strategy) return false
    if (filters.exitReason && trade.exit_reason !== filters.exitReason) return false
    if (filters.dateFrom && trade.exit_time < filters.dateFrom) return false
    if (filters.dateTo && trade.exit_time?.slice(0, 10) > filters.dateTo) return false
    return true
  }).sort((a, b) => {
    const aVal = a[sortConfig.key]
    const bVal = b[sortConfig.key]
    if (aVal < bVal) return sortConfig.direction === 'asc' ? -1 : 1
    if (aVal > bVal) return sortConfig.direction === 'asc' ? 1 : -1
    return 0
  })

  useEffect(()=>setPagination(p=>({...p,page:1})),[filters])
  // Pagination
  const totalPages = Math.ceil(filteredTrades.length / pagination.pageSize)
  const paginatedTrades = filteredTrades.slice(
    (pagination.page - 1) * pagination.pageSize,
    pagination.page * pagination.pageSize
  )

  const handleSort = (key) => {
    setSortConfig(prev => ({
      key,
      direction: prev.key === key && prev.direction === 'asc' ? 'desc' : 'asc'
    }))
  }

  if (loading) return <div className="loading">Loading history...</div>
  if (error) return <div className="error">{error}</div>

  return (
    <div className="page">
      <div className="page-header">
        <h1>Trade History</h1>
        <div style={{ display: 'flex', gap: '12px' }}>
          <ExportSelection target="trades" ids={filteredTrades.filter(t=>!selected.length||selected.includes(t.id)).map(t=>t.id)}/>
        </div>
      </div>

<<<<<<< HEAD
      <p>{trades.length} records loaded{cursor?' · filters apply to loaded records':''}. {cursor&&<button disabled={more} onClick={older}>Load older trades</button>}</p>{loadError&&<p role="alert">{loadError}</p>}
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
      {/* Filters */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <div className="card-header">
          <span className="card-title">Filters</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px' }}>
          <div>
            <label className="stat-label">Search</label>
            <input
              className="input"
              placeholder="Ticket, direction, strategy..."
              value={filters.search}
              onChange={e => setFilters(prev => ({ ...prev, search: e.target.value, page: 1 }))}
            />
          </div>
          <div>
            <label className="stat-label">Direction</label>
            <select className="input" value={filters.direction} onChange={e => setFilters(prev => ({ ...prev, direction: e.target.value, page: 1 }))}>
              <option value="">All</option>
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </select>
          </div>
          <div>
            <label className="stat-label">Strategy</label>
            <select className="input" value={filters.strategy} onChange={e => setFilters(prev => ({ ...prev, strategy: e.target.value, page: 1 }))}>
              <option value="">All</option>
              {strategies.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="stat-label">Exit Reason</label>
            <select className="input" value={filters.exitReason} onChange={e => setFilters(prev => ({ ...prev, exitReason: e.target.value, page: 1 }))}>
              <option value="">All</option>
              {exitReasons.map(r => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <label className="stat-label">Date From</label>
            <input className="input" type="date" value={filters.dateFrom} onChange={e => setFilters(prev => ({ ...prev, dateFrom: e.target.value, page: 1 }))} />
          </div>
          <div>
            <label className="stat-label">Date To</label>
            <input className="input" type="date" value={filters.dateTo} onChange={e => setFilters(prev => ({ ...prev, dateTo: e.target.value, page: 1 }))} />
          </div>
        </div>
      </div>

      <label>Outcome <select value={filters.outcome} onChange={e=>setFilters({...filters,outcome:e.target.value})}><option value="">All</option><option value="profit">Profit</option><option value="loss">Loss</option></select></label>
      {/* Results */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
          <span className="stat-label">Showing {paginatedTrades.length} of {filteredTrades.length} trades</span>
        </div>

        <div className="table-container">
          <table>
            <thead>
              <tr>
                {[
                  { key: 'ticket', label: 'Ticket' },
                  { key: 'direction', label: 'Dir' },
                  { key: 'entry_time', label: 'Entry Time' },
                  { key: 'exit_time', label: 'Exit Time' },
                  { key: 'entry_price', label: 'Entry' },
                  { key: 'exit_price', label: 'Exit' },
                  { key: 'sl', label: 'SL' },
                  { key: 'tp', label: 'TP' },
                  { key: 'volume', label: 'Vol' },
<<<<<<< HEAD
                  { key: 'gross_profit', label: 'Gross' },{ key:'commission',label:'Commission' },{ key:'swap',label:'Swap' },{ key: 'net_profit', label: 'Net P/L' },
=======
                  { key: 'net_profit', label: 'P/L' },
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
                  { key: 'realized_r', label: 'R' },
                  { key: 'risk_percent', label: 'Risk%' },
                  { key: 'strategy', label: 'Strategy' },
                  { key: 'exit_reason', label: 'Exit' },
                  { key: 'duration_hours', label: 'Dur.' }
                ].map(col => (
                  <th key={col.key} onClick={() => handleSort(col.key)} style={{ cursor: 'pointer', userSelect: 'none' }}>
                    {col.label}
                    {sortConfig.key === col.key && (
                      <span>{sortConfig.direction === 'asc' ? ' ▲' : ' ▼'}</span>
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {paginatedTrades.map(trade => (
                <tr key={trade.id}>
                  <td className="mono"><label><input type="checkbox" aria-label={'Select trade '+trade.id} checked={selected.includes(trade.id)} onChange={e=>S(e.target.checked?[...selected,trade.id]:selected.filter(x=>x!==trade.id))}/>{trade.ticket}</label><TicketAudit ticket={trade.ticket}/><Review kind="trade" id={trade.id}/></td>
                  <td><span className={`badge ${trade.direction === 'BUY' ? 'badge-green' : 'badge-red'}`}>{trade.direction}</span></td>
                  <td>{formatDateTime(trade.entry_time)}</td>
                  <td>{formatDateTime(trade.exit_time)}</td>
                  <td className="mono">{trade.entry_price.toFixed(2)}</td>
                  <td className="mono">{trade.exit_price.toFixed(2)}</td>
                  <td className="mono">{trade.sl?.toFixed(2) || 'N/A'}</td>
                  <td className="mono">{trade.tp?.toFixed(2) || 'N/A'}</td>
<<<<<<< HEAD
                  <td className="mono">{trade.volume}</td>{['gross_profit','commission','swap'].map(k=><td key={k}>{formatCurrency(trade[k])}</td>)}
=======
                  <td className="mono">{trade.volume}</td>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
                  <td className="mono" style={{ color: trade.net_profit >= 0 ? 'var(--accent-green)' : 'var(--accent-red)' }}>
                    {trade.net_profit >= 0 ? '+' : ''}{formatCurrency(trade.net_profit)}
                  </td>
                  <td className="mono" style={{ color: trade.realized_r >= 0 ? 'var(--accent-green)' : 'var(--accent-red)' }}>
                    {trade.realized_r >= 0 ? '+' : ''}{trade.realized_r.toFixed(2)}R
                  </td>
                  <td className="mono">{trade.risk_percent}%</td>
                  <td><span className="badge badge-blue">{trade.strategy || 'N/A'}</span></td>
                  <td><span className={`badge ${trade.exit_reason === 'TP' ? 'badge-green' : trade.exit_reason === 'SL' ? 'badge-red' : 'badge-gray'}`}>{trade.exit_reason}</span></td>
                  <td className="mono">{formatDuration(trade.duration_hours)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', justifyContent: 'center', gap: '8px', marginTop: '16px' }}>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => setPagination(prev => ({ ...prev, page: prev.page - 1 }))}
              disabled={pagination.page === 1}
            >
              Previous
            </button>
            <span style={{ display: 'flex', alignItems: 'center', color: 'var(--text-secondary)' }}>
              Page {pagination.page} of {totalPages}
            </span>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => setPagination(prev => ({ ...prev, page: prev.page + 1 }))}
              disabled={pagination.page === totalPages}
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  )
}