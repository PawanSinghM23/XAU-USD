import {Review,ExportSelection,TicketAudit} from '../components/Operator'
import { useEffect, useState } from 'react'
import { api } from '../services/api'

export default function Journal() {
  const [commands,C]=useState(null)
  const [journal, setJournal] = useState(null)
  const [search,F]=useState("")
  const filtered=(journal?.requests||[]).filter(r=>[r.id,r.ticket,r.symbol,r.status,r.at].join(" ").toLowerCase().includes(search.toLowerCase()))
  useEffect(() => {
    let running = true, timer
    const poll = async () => {
      try {
        const result = await api.get('/api/execution-journal')
        if(running)C((await api.get("/api/operator/commands")).data)
        if (running) setJournal(Array.isArray(result.data?.requests) ? result.data : null)
      } catch {
        if (running) setJournal(null)
      } finally {
        if (running) timer = setTimeout(poll, 5000)
      }
    }
    poll()
    return () => { running = false; clearTimeout(timer) }
  }, [])
  return <section><h2>Execution journal</h2>
    {!journal ? <p>Local journal unavailable.</p> : <>
      <p>{journal.mode} · SQLite records as of {journal.observed_at}</p>
      <p>Active reservations: {journal.reservations} · Reserved risk (account currency): {journal.reserved_risk}</p>
      <p>{journal.entries_blocked_by_request ? 'Request reconciliation required.' : 'No unresolved request reported.'}</p>
      <label>Search requests <input value={search} onChange={e=>F(e.target.value)} placeholder="Status, time, symbol or ticket"/></label><ExportSelection target="requests" ids={filtered.map(r=>r.id)}/>
      <table><caption>Most recent 100 submission requests</caption>
        <thead><tr>{['Request', 'Time (UTC)', 'Symbol', 'Lots', 'Order', 'State'].map(t => <th key={t}>{t}</th>)}</tr></thead>
        <tbody>{filtered.map(r => <tr key={r.id}><td>{r.id}<Review kind="request" id={r.id}/></td><td>{r.at}</td><td>{r.symbol}</td>
          <td>{r.volume}</td><td>{r.ticket?<TicketAudit ticket={r.ticket}/>:'Unknown'}</td><td>{r.status}</td></tr>)}</tbody>
      </table>
      <details><summary>Recent operator command receipts</summary><p>ACKNOWLEDGED on an API request records its HTTP response. Use the execution journal to confirm broker outcomes.</p>{commands?.filter(c=>[c.action,c.target,c.id,c.operator,c.status].join(' ').toLowerCase().includes(search.toLowerCase())).map(c=><p key={c.id}>{c.requested} · {c.operator} · {c.action} · {c.target} · {c.status} · {c.id}</p>)}</details>
    </>}
  </section>
}
