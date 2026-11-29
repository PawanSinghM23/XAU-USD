import React,{useState} from 'react'
import {api} from '../services/api'

export default function DatasetImport({refresh,onError}) {
  const [status,setStatus]=useState('')
  async function submit(event){
    event.preventDefault()
    const form=event.currentTarget, {name,profile,prices}=Object.fromEntries(new FormData(form))
    try {
      if(profile.size>65536 || prices.size>32*1024*1024)throw Error('File exceeds import limit')
      setStatus('Validating and importing…')
      const metadata=JSON.stringify(JSON.parse(await profile.text()))
      await api.put('/api/history/datasets/'+encodeURIComponent(name),new Blob([metadata,'\n',prices]),{headers:{'Content-Type':'application/octet-stream'},timeout:120000})
      await refresh(name);form.reset()
    }catch(e){onError(e.response?.data?.detail||e.message)}finally{setStatus('')}
  }
  return <details className="card"><summary>Import historical dataset</summary><form onSubmit={submit}>
    <label>Version ID <input name="name" pattern="[A-Za-z0-9][A-Za-z0-9_\-]{0,63}" required/></label>
    <label>Reviewed JSON profile <input name="profile" type="file" accept=".json" required/></label>
    <label>Original price export <input name="prices" type="file" required/></label>
    <button className="btn" disabled={!!status}>Import dataset</button><span role="status">{status}</span></form></details>
}
