import React, { useState, useEffect } from 'react'
import { Routes, Route, Link, useNavigate } from 'react-router-dom'
import { Layout, Header, Content, Footer } from './components/Layout'
import Dashboard from './pages/Dashboard'
import Positions from './pages/Positions'
import History from './pages/History'
import Performance from './pages/Performance'
import HistoricalData from './pages/HistoricalData'
import Backtesting from './pages/Backtesting'
<<<<<<< HEAD
import Notifications from './pages/Notifications'
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import Settings from './pages/Settings'
import Strategies from './pages/Strategies'
import Reports from './pages/Reports'
import Plans from './pages/Plans'
import Journal from './pages/Journal'
import { useWebSocket } from './services/websocket'
import { api } from './services/api'

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(()=>window.innerWidth>768)
  const [systemStatus, setSystemStatus] = useState(null)
  const [signedIn, setSignedIn] = useState(Boolean(sessionStorage.getItem('dashboard_token')))
  const [identity,I]=useState(null)
  useEffect(()=>{if(signedIn)api.get('/api/operator-session').then(r=>I(r.data)).catch(()=>I(null))},[signedIn])
<<<<<<< HEAD
  const [passwordMode,setPasswordMode]=useState(false)
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
  const [loginError, setLoginError] = useState('')
  const login = async (event) => {
    event.preventDefault()
    const input = event.currentTarget.elements.secret
<<<<<<< HEAD
    let token = passwordMode?input.value:input.value.trim()
    input.value = ''
    if (!token) return
    try {
      if(passwordMode){
        const name=event.currentTarget.elements.username.value
        const r=await fetch('/api/session/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,password:token}),redirect:'error',cache:'no-store'})
        if(!r.ok)throw Error()
        token=(await r.json()).session
      }
=======
    const token = input.value.trim()
    input.value = ''
    if (!token) return
    try {
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
      const response = await fetch('/api/operator-session', {
        headers: { Authorization: 'Bearer ' + token }, redirect: 'error', cache: 'no-store'
      })
      if (!response.ok || (await response.json()).authenticated !== true) throw new Error()
      sessionStorage.setItem('dashboard_token', token)
      setSignedIn(true)
      setLoginError('')
    } catch {
<<<<<<< HEAD
      setLoginError('Sign-in failed. Check your credentials and the local API.')
=======
      setLoginError('Sign-in failed. Check the local API and operator token.')
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    }
  }
  useEffect(() => {
    const logout = () => { setSignedIn(false); setSystemStatus(null) }
    window.addEventListener('operator-signed-out', logout)
    return () => window.removeEventListener('operator-signed-out', logout)
  }, [])
  const navigate = useNavigate()

  // WebSocket for live updates
  const { lastMessage } = useWebSocket(new URL('/ws', window.location.href.replace(/^http/, 'ws')).href, {
    onMessage: (data) => {
      if (data.type === 'live_update') {
        // Update global state with live data
        window.dispatchEvent(new CustomEvent('live-update', { detail: data }))
      }
    }
  })

  // Fetch initial status
  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await api.get('/api/status')
        setSystemStatus(res.data)
      } catch (err) {
        setSystemStatus(null)
      }
    }
    if (!signedIn) return
    fetchStatus()
    const interval = setInterval(fetchStatus, 10000)
    return () => clearInterval(interval)
  }, [signedIn])

  const menuItems = [
    { path: '/', label: 'Dashboard', icon: 'layout-dashboard' },
    { path: '/positions', label: 'Positions', icon: 'chart-candlestick' },
    { path: '/history', label: 'History', icon: 'history' },
    { path: '/performance', label: 'Performance', icon: 'bar-chart-2' },
    { path: '/backtesting', label: 'Backtesting', icon: 'flask-conical' },
    {path:'/historical-data',label:'Historical Data',icon:'flask-conical'},
    { path:'/strategies',label:'Strategies',icon:'chart-candlestick' },
    { path:'/reports',label:'Reports',icon:'bar-chart-2' },
    { path: '/plans', label:'Trade plans', icon:'flask-conical' },
    { path: '/journal', label: 'Execution journal', icon: 'history' },
<<<<<<< HEAD
    { path: '/notifications', label: 'Notifications', icon: 'settings' },
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    { path: '/settings', label: 'Settings', icon: 'settings' }
  ]

  return (
    <Layout items={menuItems} sidebarOpen={sidebarOpen} setSidebarOpen={setSidebarOpen}>
      <Header systemStatus={systemStatus} onMenuClick={() => setSidebarOpen(!sidebarOpen)} />
      <Content>
<<<<<<< HEAD
        {!signedIn && <form onSubmit={login}><label>Sign-in method <select value={passwordMode?'password':'token'} onChange={e=>setPasswordMode(e.target.value==='password')}><option value="token">Operator token</option><option value="password">Password account</option></select></label>{passwordMode&&<label>Username <input name="username" required autoComplete="username"/></label>}<label>{passwordMode?'Password':'Operator token'} <input name="secret" type="password" autoComplete="off" required /></label>
          <button type="submit">Sign in</button><p role="status">{loginError || 'Disconnected. Sign in to view the local trading journal.'}</p></form>}
        {signedIn&&identity&&<p>{identity.name} · {identity.role}{identity.role==="viewer"?" · Read access only":identity.role==="analyst"?" · Analysis and annotations only":""}</p>}
        {signedIn && <button onClick={async() => { try{await api.post('/api/session/logout')}catch{setLoginError('Could not confirm sign-out. Retry.');return}sessionStorage.removeItem('dashboard_token');window.location.reload() }}>Sign out</button>}
=======
        {!signedIn && <form onSubmit={login}><label>Operator token <input name="secret" type="password" autoComplete="off" required /></label>
          <button type="submit">Sign in</button><p role="status">{loginError || 'Disconnected. Sign in to view the local trading journal.'}</p></form>}
        {signedIn&&identity&&<p>{identity.name} · {identity.role}{identity.role==="viewer"?" · Read access only":identity.role==="analyst"?" · Analysis and annotations only":""}</p>}
        {signedIn && <button onClick={() => { sessionStorage.removeItem('dashboard_token'); window.location.reload() }}>Sign out</button>}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
        {signedIn && <Routes>
          <Route path="/" element={<Dashboard status={systemStatus} />} />
          <Route path="/positions" element={<Positions />} />
          <Route path="/history" element={<History />} />
          <Route path="/performance" element={<Performance />} />
          <Route path="/historical-data" element={<HistoricalData/>}/>
          <Route path="/backtesting" element={<Backtesting />} />
          <Route path="/strategies" element={<Strategies />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/plans" element={<Plans />} />
          <Route path="/journal" element={<Journal />} />
<<<<<<< HEAD
          <Route path="/notifications" element={<Notifications role={identity?.role}/>} />
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
          <Route path="/settings" element={<Settings />} />
        </Routes>}
      </Content>
      <Footer />
    </Layout>
  )
}

export default App