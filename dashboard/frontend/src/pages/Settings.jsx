import {Preferences,VolumeLimit,EngineProfile} from '../components/Operator'
import React, { useEffect, useState } from 'react'
import { api } from '../services/api'

function Fields({values}){return <dl>{Object.entries(values).map(([key,value])=><React.Fragment key={key}><dt>{key.replaceAll('_',' ')}</dt><dd>{value===null?'Unavailable':typeof value==='object'?<Fields values={value}/>:String(value)}</dd></React.Fragment>)}</dl>}
export default function Settings() {
  const [settings, setSettings] = useState(null)
  const [message, setMessage] = useState('')
  useEffect(() => {
    api.get('/api/operator-config').then(r => setSettings(r.data))
      .catch(() => setMessage('Active configuration unavailable.'))
  }, [])
  const revoke = async () => {
    if (!window.confirm('Revoke this LIVE session? Automated management will also stop. Supervise any remaining positions in the terminal.')) return
    try {
      await api.post('/api/control/revoke_live')
      setMessage('Console grant revoked. Verify positions in the terminal.')
    } catch { setMessage('Revocation could not be verified. Check the agent and terminal.') }
  }
  return <section><h2>Operator configuration</h2>
    <EngineProfile/><VolumeLimit kind="settings" target="volume"/><Preferences/>
    <p>Session toggles restrict future entries. H1 toggles can require additional confirmation for the named strategy. Daily report notifications do not affect emergency alerts or risk checks.</p>
    <p>Risk per trade is bounded by the trading request, the active mode default, and its hard cap. Saving a risk override aligns both defaults; the hard cap remains independently enforced.</p>
    <p role="status">{message}</p>
    {settings?.trading?.mode === 'LIVE' && <button className="btn" onClick={revoke}>Revoke LIVE session</button>}
    {settings && Object.entries(settings).map(([section,values])=><details className="card" key={section}><summary>{section} · running configuration</summary><Fields values={values}/></details>)}
  </section>
}
