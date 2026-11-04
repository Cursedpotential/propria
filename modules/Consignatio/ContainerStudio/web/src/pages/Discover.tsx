import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Check, FolderOpen, HardDrive, Layers, ScanLine, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { EmptyState, ErrorState, Loading } from '../components/State'
export function Discover(){
 const client=useQueryClient(); const {data:roots,isPending,error}=useQuery({queryKey:['roots'],queryFn:api.roots})
 const [root,setRoot]=useState(''),[provider,setProvider]=useState('auto'),[zip,setZip]=useState(false)
 const mutation=useMutation({mutationFn:()=>api.scan(root||roots?.[0]?.id||'',provider,zip),onSuccess:async()=>{await client.invalidateQueries({queryKey:['containers']});await client.invalidateQueries({queryKey:['packages']});await client.invalidateQueries({queryKey:['findings']});await client.invalidateQueries({queryKey:['roster']})}})
 if(isPending)return <Loading/>
 if(error)return <ErrorState error={error}/>
 const selected=root||roots?.[0]?.id||''
 return <div className="fade-in"><div className="page-heading"><div><div className="eyebrow">NON-DESTRUCTIVE DISCOVERY</div><h1>Inspect a source collection</h1><p>Recognize container boundaries, extract inner packages and persist only metadata in your selected SurrealDB workspace.</p></div></div>
 <section className="discovery-card"><div className="discovery-intro"><div className="discovery-bigicon"><ScanLine size={26}/></div><div><h2>Start a read-only scan</h2><p>Original ZIPs, extracted directories and source files will not be modified.</p></div></div>
 {!roots?.length?<EmptyState title="No authorized scan roots" subtitle={'Set CS_SCAN_ROOTS_JSON on the local API to register folders. No arbitrary file-system browsing is exposed to the web UI.'} icon={<FolderOpen size={27}/>}/>:<form onSubmit={e=>{e.preventDefault();mutation.mutate()}} className="discovery-form">
 <label>Source directory<select value={selected} onChange={e=>setRoot(e.target.value)}>{roots.map(item=><option key={item.id} value={item.id} disabled={!item.exists}>{item.name}{!item.exists?' (unavailable)':''}</option>)}</select></label>
 <label>Provider detector<select value={provider} onChange={e=>setProvider(e.target.value)}><option value="auto">Auto-detect source type</option><option value="phone">Phone messages</option><option value="snapchat">Snapchat</option><option value="facebook">Facebook / Messenger</option><option value="google_takeout">Google Takeout</option><option value="generic">Unclassified</option></select></label>
 <label className="toggle-row"><input type="checkbox" checked={zip} onChange={e=>setZip(e.target.checked)}/><div><strong>Inspect archive directories</strong><small>List ZIP members without extracting the archive</small></div></label>
 <button className="primary-action" type="submit" disabled={mutation.isPending||!selected}>{mutation.isPending?'Scanning…':'Scan and catalog'}<ArrowRight size={17}/></button>
 </form>}
 {mutation.error&&<div className="error-banner">{mutation.error instanceof Error?mutation.error.message:'Scan failed'}</div>}
 {mutation.data&&<div className="success-banner"><Check size={21}/><div><strong>Scan indexed successfully</strong><span>{mutation.data.containers} containers · {mutation.data.packages} packages · {mutation.data.unresolved} unresolved findings</span></div></div>}
 </section>
 <div className="feature-row"><div><HardDrive size={20}/><strong>Local or hosted SurrealDB</strong><p>The same unit model runs against either configured backend.</p></div><div><Layers size={20}/><strong>Linked packages</strong><p>One container can hold many selected logical packages.</p></div><div><ShieldCheck size={20}/><strong>Source preservation</strong><p>Detection, grouping and review never rewrite originals.</p></div></div></div>
}
