import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Archive, ChevronRight, Database, Download, FileArchive, Folder, Layers, Search, X } from 'lucide-react'
import { api } from '../api'
import { downloadApi } from '../transport'
import type { ContainerUnit } from '../types'
import { EmptyState, ErrorState, Loading, ShortId, Tag } from '../components/State'

export function Containers(){
  const {data, isPending, error}=useQuery({queryKey:['containers'],queryFn:api.containers})
  const {data:packages}=useQuery({queryKey:['packages'],queryFn:()=>api.packages()})
  const [downloadNote,setDownloadNote]=useState('')
  const [query,setQuery]=useState(''),[provider,setProvider]=useState('all'),[selected,setSelected]=useState<ContainerUnit|null>(null)
  const filtered=useMemo(()=> (data||[]).filter(x=>(provider==='all'||provider===x.provider)&&(`${x.export_key} ${x.provider} ${x.account_id||''}`.toLowerCase().includes(query.toLowerCase()))),[data,provider,query])
  if(isPending) return <Loading/>
  if(error) return <ErrorState error={error}/>
  const types=[...new Set((data||[]).map(v=>v.provider))]
  const details = (packages||[]).filter(x=>x.container_id===selected?.unit_id)
  return <div className="fade-in">
    <div className="page-heading"><div><div className="eyebrow">SOURCE STRUCTURE</div><h1>Containers</h1><p>Every associated source file belongs to its logical container, even when scattered across folders.</p></div></div>
    {downloadNote&&<p role="status" className="inline-note">{downloadNote}</p>}
    <div className="toolbar"><div className="search-field"><Search size={17}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search source, identity, provider…" aria-label="Search containers"/></div><select value={provider} onChange={e=>setProvider(e.target.value)} aria-label="Filter provider"><option value="all">All providers</option>{types.map(v=><option key={v} value={v}>{v}</option>)}</select><span className="record-count">{filtered.length} containers</span></div>
    {filtered.length===0?<div className="surface"><EmptyState title="No matching containers" subtitle="Use Discovery to index a source folder, or change the filter."/></div>:
      <div className="container-grid">{filtered.map(c=><button className="container-tile" key={c.unit_id} onClick={()=>setSelected(c)}>
        <div className="tile-head"><span className="tile-icon"><FileArchive size={21}/></span><Tag tone={c.confidence==='verified'?'teal':'neutral'}>{c.provider}</Tag></div>
        <strong title={c.export_key}>{c.export_key}</strong><div className="tile-sub"><span><Layers size={14}/> {details?.length && selected?.unit_id===c.unit_id?details.length:(packages||[]).filter(p=>p.container_id===c.unit_id).length} packages</span><span><Folder size={14}/> {c.member_count} members</span></div>
        <div className="tile-foot"><ShortId id={c.unit_id}/><ChevronRight size={16}/></div></button>)}</div>}
    {selected&&<div className="drawer-backdrop" onClick={()=>setSelected(null)} role="presentation"><aside className="detail-drawer" onClick={e=>e.stopPropagation()} aria-label="Container details"><div className="drawer-top"><span className="eyebrow">CONTAINER DETAIL</span><button className="icon-button" onClick={()=>setSelected(null)} aria-label="Close"><X size={19}/></button></div><div className="drawer-heading"><Archive size={24}/><h2>{selected.export_key}</h2></div><Tag>{selected.provider}</Tag><p className="detail-caption">{selected.payload.completeness} · {selected.member_count} source members</p><div className="divider-space"/>
      <h3 className="section-subtitle">Identity and provenance</h3><dl className="data-list"><dt>Container ID</dt><dd><ShortId id={selected.unit_id}/></dd><dt>Account</dt><dd>{selected.account_id||'Not established'}</dd><dt>Confidence</dt><dd>{selected.confidence}</dd><dt>Source set</dt><dd>{selected.source_label||'—'}</dd><dt>Archive members</dt><dd>{selected.payload.archives?.length||0}</dd></dl><h3 className="section-subtitle">Inner packages ({details.length})</h3><div className="drawer-items">{details.length===0?<p className="muted">No package candidates found.</p>:details.map(p=><div className="drawer-item" key={p.unit_id}><Database size={16}/><div><strong>{p.group_key}</strong><small>{p.representation} · {p.member_count} members</small></div><Tag tone={p.selection==='keep'?'teal':'neutral'}>{p.selection}</Tag></div>)}</div><button className="secondary-action wide" onClick={()=>void downloadApi('/api/containers/'+encodeURIComponent(selected.unit_id)+'/sidecars.zip','container-studio-'+selected.unit_id+'-sidecars.zip').then(saved=>setDownloadNote(saved?'Export saved.':'Save canceled.')).catch(e=>setDownloadNote(e instanceof Error?e.message:'Export failed'))}><Download size={17}/> Download kept-package sidecars</button>
      </aside></div>}
  </div>
}
