import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowUpRight, CheckCheck, CloudUpload, Database, Download, GitBranch, Link2, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { downloadApi } from '../transport'
import { EmptyState, ErrorState, Loading, ShortId, Tag } from '../components/State'
export function Platform(){
 const client=useQueryClient(),{data:containers,isPending,error}=useQuery({queryKey:['containers'],queryFn:api.containers})
 const {data:packages}=useQuery({queryKey:['packages'],queryFn:()=>api.packages()})
 const {data:outbox}=useQuery({queryKey:['outbox'],queryFn:api.outbox})
 const [note,setNote]=useState('')
 const stage=useMutation({mutationFn:api.stage,onSuccess:async r=>{setNote('Staged locally as '+r.outbox_id+'. No remote catalog was changed.');await client.invalidateQueries({queryKey:['outbox']})},onError:e=>setNote(e instanceof Error?e.message:'Could not stage bundle')})
 async function download(id:string){try {const saved=await downloadApi('/api/units/'+encodeURIComponent(id)+'/bundle?kept_only=true',`container-studio-unit-${id}.json`);setNote(saved?'Unit bundle saved.':'Save canceled.')}catch(e){setNote(e instanceof Error?e.message:'Unable to export bundle')}}
 if(isPending)return <Loading/>
 if(error)return <ErrorState error={error}/>
 return <div className="fade-in"><div className="page-heading"><div><div className="eyebrow">PLATFORM INTEGRATION</div><h1>Unit bridge <span className="heading-muted">& publication</span></h1><p>Give Intake and Probata stable, navigable container and package identities without re-ingesting source bytes.</p></div></div>
 <div className="bridge-steps"><div><div className="bridge-icon"><Database size={21}/></div><strong>Local unit model</strong><small>SurrealDB records and graph links</small></div><span className="bridge-line"/><div><div className="bridge-icon"><GitBranch size={21}/></div><strong>Unit contract v1</strong><small>Versioned JSON with source pointers</small></div><span className="bridge-line"/><div><div className="bridge-icon"><CloudUpload size={21}/></div><strong>Platform catalog</strong><small>Explicit publisher, no silent writes</small></div></div>
 <section className="surface"><div className="surface-head"><div><h2>Containers ready for handoff</h2><p>Stage an immutable revision locally or export its unit bundle</p></div><Tag tone="blue">Stage only</Tag></div>
 {containers?.length===0?<EmptyState title="No containers to export" subtitle="Run discovery, then mark the packages you want to use in the platform."/>:<div className="items-list">{containers?.map(c=>{const keep=(packages||[]).filter(p=>p.container_id===c.unit_id&&p.selection==='keep').length;return <div key={c.unit_id} className="item-row bridge-row"><div className="source-square"><Link2 size={19}/></div><div className="item-main"><strong>{c.export_key}</strong><small>{keep} packages kept · <ShortId id={c.unit_id}/></small></div><div className="bridge-actions"><button className="small-outline" onClick={()=>download(c.unit_id)} title="Export a versioned unit bundle"><Download size={15}/> Export JSON</button><button className="small-solid" disabled={!keep||stage.isPending} onClick={()=>stage.mutate(c.unit_id)}><CloudUpload size={15}/> Stage</button></div></div>})}</div>}
 </section>
 {note&&<div className="inline-note"><CheckCheck size={17}/>{note}</div>}
 <section className="surface"><div className="surface-head"><div><h2>Publication outbox</h2><p>Local staged bundles; not yet delivered to platform PostgreSQL</p></div><ArrowUpRight size={17}/></div>{!outbox?.length?<EmptyState title="No staged revisions" subtitle="Bundles enter the outbox only when you select Stage."/>:<div className="items-list">{outbox.map(o=><div className="item-row" key={o.outbox_id}><div className="source-square"><CloudUpload size={18}/></div><div className="item-main"><strong><ShortId id={o.outbox_id}/></strong><small>Container <ShortId id={o.container_id}/> · {o.contract}</small></div><Tag tone="yellow">{o.state}</Tag></div>)}</div>}</section>
 <div className="notice neutral"><ShieldCheck size={20}/><div><strong>No automatic platform writes</strong><span>Hosted SurrealDB can hold the workspace directly. PostgreSQL publication still requires a separately configured, schema-approved publisher and verified acknowledgement.</span></div></div>
 </div>
}
