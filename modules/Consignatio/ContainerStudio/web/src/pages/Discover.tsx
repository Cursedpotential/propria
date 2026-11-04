import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Check, FolderOpen, ScanLine } from 'lucide-react'
import { api } from '../api'
import { EmptyState, ErrorState, Loading } from '../components/State'
import { ContainerCard, FindingList } from '../components/ContainerCard'
export function Discover(){
 const client=useQueryClient(); const {data:roots,isPending,error}=useQuery({queryKey:['roots'],queryFn:api.roots})
 const [root,setRoot]=useState(''),[provider,setProvider]=useState('auto'),[zip,setZip]=useState(false)
 const mutation=useMutation({mutationFn:()=>api.scan(root||roots?.[0]?.id||'',provider,zip),onSuccess:async()=>{await client.invalidateQueries({queryKey:['containers']});await client.invalidateQueries({queryKey:['packages']});await client.invalidateQueries({queryKey:['findings']});await client.invalidateQueries({queryKey:['roster']});await client.invalidateQueries({queryKey:['container-view']})}})
 if(isPending)return <Loading/>
 if(error)return <ErrorState error={error}/>
 const selected=root||roots?.[0]?.id||''
 return <div className="fade-in"><div className="page-heading"><div><div className="eyebrow">NON-DESTRUCTIVE DISCOVERY</div><h1>Inspect a source collection</h1><p>Pick a folder, scan it read-only, and review what it found below.</p></div></div>
 <section className="discovery-card"><div className="discovery-intro"><div className="discovery-bigicon"><ScanLine size={26}/></div><div><h2>Start a read-only scan</h2><p>Nothing in the source folder is changed.</p></div></div>
 {!roots?.length?<EmptyState title="No authorized scan roots" subtitle={'Set CS_SCAN_ROOTS_JSON on the local API to register folders. No arbitrary file-system browsing is exposed to the web UI.'} icon={<FolderOpen size={27}/>}/>:<form onSubmit={e=>{e.preventDefault();mutation.mutate()}} className="discovery-form">
 <label>Source directory<select value={selected} onChange={e=>setRoot(e.target.value)}>{roots.map(item=><option key={item.id} value={item.id} disabled={!item.exists}>{item.name}{!item.exists?' (unavailable)':''}</option>)}</select></label>
 <label>Provider detector<select value={provider} onChange={e=>setProvider(e.target.value)}><option value="auto">Auto-detect source type</option><option value="phone">Phone messages</option><option value="snapchat">Snapchat</option><option value="facebook">Facebook / Messenger</option><option value="google_takeout">Google Takeout</option><option value="generic">Unclassified</option></select></label>
 <label className="toggle-row"><input type="checkbox" checked={zip} onChange={e=>setZip(e.target.checked)}/><div><strong>Inspect archive directories</strong><small>List ZIP members without extracting the archive</small></div></label>
 <button className="primary-action" type="submit" disabled={mutation.isPending||!selected}>{mutation.isPending?'Scanning…':'Scan and catalog'}<ArrowRight size={17}/></button>
 </form>}
 {mutation.error&&<div className="error-banner">{mutation.error instanceof Error?mutation.error.message:'Scan failed'}</div>}
 {mutation.data&&<div className="success-banner"><Check size={21}/><div><strong>Scanned {mutation.data.source_label}</strong><span>{mutation.data.containers} containers · {mutation.data.packages} packages · {mutation.data.unresolved} unresolved findings</span></div></div>}
 </section>
 {mutation.data&&<div className="scan-results">
  {mutation.data.container_ids.length===0&&<EmptyState title="Nothing grouped into a container" subtitle="See the findings below for the files that were seen."/>}
  {mutation.data.container_ids.map(id=><ContainerCard key={id} id={id}/>)}
  {mutation.data.scope_findings.length>0&&<section className="surface pad"><h3 className="section-subtitle">Findings outside any container</h3><FindingList findings={mutation.data.scope_findings.map(f=>({code:f.code,payload:f}))}/></section>}
 </div>}
 </div>
}
