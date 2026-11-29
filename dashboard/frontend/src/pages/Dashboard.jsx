import React, { useState, useEffect } from 'react'
import { useLiveUpdate } from '../hooks/useLiveUpdate'
<<<<<<< HEAD
import {Facts} from '../components/ResearchDetails'
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import { api } from '../services/api'
import { StatCard, MarketPanel, StructurePanel, LiquidityPanel, OrderBlockPanel, FVGPanel, PremiumDiscountPanel, ControlPanel } from '../components/DashboardComponents'
import { formatCurrency, formatNumber } from '../utils/format'

export default function Dashboard({status}) {
  const [refresh,refreshNow]=useState(0)
  const [account, setAccount] = useState(null)
  const [market, setMarket] = useState(null)
  const [performance, setPerformance] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activity, setActivity] = useState(null)
  const [system,setSystem]=useState(null)
  const [risk, setRisk] = useState(null)
  const [error, setError] = useState(null)

  // Live updates from WebSocket
  const liveData = useLiveUpdate()

  // Fetch initial data
  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true)
        const paths = ['account','market','performance','monitor/activity','risk','system-health']
        const results = await Promise.allSettled(paths.map(p => api.get('/api/'+p)))
        const setters = [setAccount,setMarket,setPerformance,setActivity,setRisk,setSystem]
        results.forEach((r,i) => setters[i](r.status === 'fulfilled' ? r.value.data : null))
        setError(paths.filter((p,i)=>results[i].status==='rejected').join(', '))
      } catch (err) {
        setError('Failed to load dashboard data')
        // Axios errors may include the Authorization header.
      } finally {
        setLoading(false)
      }
    }

    fetchData()
    const interval = setInterval(fetchData, 30000)
    return () => clearInterval(interval)
  }, [refresh])

  // Merge live data with fetched data
  const displayAccount = account
  const displayMarket = liveData.market || market
  const displayPositions = status?.mt5_connected && Array.isArray(liveData.positions) ? liveData.positions : null

  if (loading && !account) {
    return <div className="loading">Loading dashboard...</div>
  }

  const health = status?.quote_health
  const shown = v => v == null ? 'Unavailable' : typeof v === 'boolean' ? (v ? 'Yes' : 'No') : String(v)
  return (
    <div className="dashboard">
      {error && <p role="status">Unavailable: {error}</p>}
      <section className="card"><h2>Entry diagnostics</h2><button onClick={()=>refreshNow(n=>n+1)}>Refresh account and market snapshot</button>
        <p>{!status?"UNKNOWN":!status.mt5_connected?"DISCONNECTED":status.kill_switch_active||status.trading_paused?"BLOCKED":!health?.ok?"WARNING":"HEALTHY"} · Last quote {shown(status?.market_data?.last_update)}</p>
        <p>{status ? (status.trading_paused ? 'Entries paused' : 'Every order requires a fresh gate check') : 'Entry state unavailable'}</p>
        <p>Sample UTC: {shown(health?.checked_at_utc)} · Quote: {shown(health?.state)} · Age: {shown(health?.age_seconds)} s</p>
        <p>{health?.reasons?.join(' · ')}</p>
        <p>Account permits trading: {shown(health?.account_trade_allowed)} · Terminal Algo Trading: {shown(health?.terminal_algo_trading)} · Kill switch: {shown(status?.kill_switch_active)}</p>
        <p>Journal: {shown(system?.journal)} · Free disk: {system ? (system.free_bytes/2**30).toFixed(1)+" GiB" : "Unavailable"}</p>
        <p>Last gate observation: {status?.last_gate ? status.last_gate.at + ' · ' + status.last_gate.reason : 'No recorded check'}</p>
        <p>Telegram command polling: {shown(status?.telegram_polling?.state)} · Last successful poll (UTC): {shown(status?.telegram_polling?.last_success_utc)}</p>
        <p>Configured strategies: {status?.active_strategies?.join(', ') || 'Unavailable'}</p>
<<<<<<< HEAD
        <details><summary>Quote fields, candle checks and risk checks</summary><Facts value={{health,risk,lastGate:status?.last_gate}}/></details>
      </section>
      <section className="card"><h3>Pending orders and recent plans</h3>
        <p>{activity?.pending ? activity.pending.length+' owned pending orders' : 'Broker orders unavailable'}</p>
        <details><summary>Inspect orders and signal history</summary><Facts value={activity}/></details>
=======
        <details><summary>Quote fields, candle checks and risk checks</summary><pre style={{overflow:'auto'}}>{JSON.stringify({health,risk,lastGate:status?.last_gate},null,2)}</pre></details>
      </section>
      <section className="card"><h3>Pending orders and recent plans</h3>
        <p>{activity?.pending ? activity.pending.length+' owned pending orders' : 'Broker orders unavailable'}</p>
        <details><summary>Inspect orders and signal history</summary><pre style={{overflow:'auto'}}>{activity ? JSON.stringify(activity,null,2) : 'Unavailable'}</pre></details>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
      </section>
      {/* Top Stats Row */}
      <div className="grid grid-5">
        <StatCard
          label="Balance"
          value={displayAccount ? formatCurrency(displayAccount.balance,displayAccount.currency) : 'Unavailable'}
          icon="wallet"
        />
        <StatCard
          label="Equity"
          value={displayAccount ? formatCurrency(displayAccount.equity,displayAccount.currency) : 'Unavailable'}
          icon="trending-up"
          trend={displayAccount && displayAccount.floating_pl ? formatCurrency(displayAccount.floating_pl,displayAccount.currency) : null}
          trendPositive={displayAccount && displayAccount.floating_pl >= 0}
        />
        <StatCard
          label="Free Margin"
          value={displayAccount ? formatCurrency(displayAccount.free_margin,displayAccount.currency) : 'Unavailable'}
          icon="credit-card"
        />
        <StatCard label="Used margin" value={formatCurrency(displayAccount?.margin,displayAccount?.currency)} />
        <StatCard
          label="Margin Level"
          value={Number.isFinite(displayAccount?.margin_level) ? `${displayAccount.margin_level.toFixed(1)}%` : 'Unavailable'}
          icon="gauge"
          warning={displayAccount && displayAccount.margin_level < 200}
        />
        <StatCard
          label="Daily P/L"
          value={displayAccount ? formatCurrency(displayAccount.daily_pl,displayAccount.currency) : 'Unavailable'}
          icon="calendar"
          trendPositive={displayAccount && (displayAccount.daily_pl || 0) >= 0}
        />
      </div>

<<<<<<< HEAD
      <details className="card"><summary>Zone boundaries and mitigation by timeframe</summary><Facts value={displayMarket?.zones}/></details>
=======
      <details className="card"><summary>Zone boundaries and mitigation by timeframe</summary><pre>{JSON.stringify(displayMarket?.zones ?? null,null,2)}</pre></details>
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
      {/* Main Grid */}
      <div className="grid grid-2" style={{ marginTop: '20px' }}>
        {/* Market Panel */}
        <MarketPanel market={displayMarket} tick={liveData.tick} />

        {/* Structure Panel */}
        <StructurePanel structure={displayMarket?.structure} />
      </div>

      <div className="grid grid-3" style={{ marginTop: '20px' }}>
        <LiquidityPanel liquidity={displayMarket?.liquidity} />
        <OrderBlockPanel orderBlocks={displayMarket?.order_blocks} />
        <FVGPanel fvgs={displayMarket?.fvgs} />
      </div>

      <div className="grid grid-2" style={{ marginTop: '20px' }}>
        <PremiumDiscountPanel premiumDiscount={displayMarket?.premium_discount} />
        <ControlPanel
          positions={displayPositions}
          account={displayAccount}
          botState={status?.bot_state} registered={status?.agent_registered}
        />
      </div>

      {/* Performance Summary */}
      {performance && performance.total_trades > 0 && (
        <div className="grid grid-4" style={{ marginTop: '20px' }}>
          <StatCard
            label="Total Trades"
            value={performance.total_trades}
            icon="list"
          />
          <StatCard
            label="Win Rate"
            value={`${performance.win_rate}%`}
            icon="target"
            positive={performance.win_rate >= 50}
          />
          <StatCard
            label="Profit Factor"
            value={typeof performance.profit_factor === 'number' ? performance.profit_factor.toFixed(2) : performance.profit_factor}
            icon="ratio"
            positive={typeof performance.profit_factor === 'number' && performance.profit_factor > 1}
          />
          <StatCard
            label="Net Profit"
            value={formatCurrency(performance.net_profit)}
            icon="dollar-sign"
            trendPositive={performance.net_profit >= 0}
          />
        </div>
      )}
    </div>
  )
}