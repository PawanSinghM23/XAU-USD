// Flat, bounded broker price tables only. The server validates the resulting CSV.
import {parquetMetadata,parquetReadObjects} from 'hyparquet'
import {compressors} from 'hyparquet-compressors'
const max=32*1024*1024
function timestamp(n,scale){
 const ns=BigInt(n)*scale,sec=ns>=0n?ns/1000000000n:(ns-999999999n)/1000000000n
 return new Date(Number(sec)*1000).toISOString().slice(0,19)+'.'+String(ns-sec*1000000000n).padStart(9,'0')
}
self.onmessage=async({data:file})=>{
 try{
  if(file.size>max)throw Error('Parquet exceeds the 32 MiB import limit')
  const buffer=await file.arrayBuffer(),meta=parquetMetadata(buffer),fields=meta.schema.slice(1)
  if(meta.num_rows>200000n||!meta.num_rows||fields.length>20||meta.row_groups.reduce((n,g)=>n+g.total_byte_size,0n)>BigInt(2*max))throw Error('Split this dataset into smaller files')
  const names=fields.map(f=>f.name.toLowerCase().replace(/^<|>$/g,''))
  const allowed=['time','date','open','high','low','close','bid','ask','tickvol','tick_volume','vol','spread','volume','real_volume']
  if(!names.includes('time')||new Set(names).size!==names.length||fields.some((f,i)=>!allowed.includes(names[i])||f.num_children||f.repetition_type==='REPEATED'||f.type==='INT96'))throw Error('Use a flat price table with a time column and documented price fields')
  const tf=fields[names.indexOf('time')],utc=tf.logical_type?.isAdjustedToUTC===true||(!tf.logical_type&&tf.converted_type?.startsWith('TIMESTAMP_'))
  const parsers={timestampFromMilliseconds:n=>timestamp(n,1000000n),timestampFromMicroseconds:n=>timestamp(n,1000n),timestampFromNanoseconds:n=>timestamp(n,1n)}
  const rows=await parquetReadObjects({file:buffer,metadata:meta,compressors,parsers})
  const chunks=[names.join(',')+'\n'];let total=chunks[0].length
  for(const r of rows){
    const row=fields.map(f=>{let v=r[f.name];if(v instanceof Date)v=v.toISOString().slice(0,10);if(v==null)return ''
      if(!['number','bigint','string'].includes(typeof v)||String(v).length>128)throw Error('Invalid price field')
      return '"'+String(v).replaceAll('"','""')+'"'}).join(',')+'\n'
    total+=row.length;if(total>max)throw Error('Converted price table exceeds import limit');chunks.push(row)
  }
  self.postMessage({file:new File(chunks,file.name+'.csv',{type:'text/csv'}),utc})
 }catch(e){self.postMessage({error:e.message||'Unreadable Parquet price table'})}
}
