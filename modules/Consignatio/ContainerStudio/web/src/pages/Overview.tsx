import { Link } from '@tanstack/react-router'
import { useQuery } from '@tanstack/react-query'
import { Archive, ArrowUpRight, Boxes, ChevronRight, CircleAlert, FolderOpen, PackageCheck, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { DateText, EmptyState, ErrorState, Loading, Tag } from '../components/State'

const providers: Record<string,string> = {google_takeout:'Google Takeout',facebook:'Facebook / Meta',snapchat:'Snapchat',phone:'Phone messages',generic:'Unclassified'}
export function Overview(){
  const containers = useQuery({queryKey:['containers'],queryFn:api.containers})
  const packages = useQuery({queryKey:['packages'],queryFn:()=>api.packages()})
  const findings = useQuery({queryKey:['findings'],queryFn:()=>api.findings()})
  if (containers.isPending || packages.isPending || findings.isPending) return <Loading/>
  if (containers.error || packages.error || findings.error) return <ErrorState error={containers.error||packages.error||findings.error}/>
  const cs=containers.data||[],ps=packages.data||[],fs=findings.data||[],kept=ps.filter(p=>p.selection==='keep')
  const groups=Object.entries(cs.reduce<Record<string,number>>((a,c)=>(a[c.provider]=(a[c.provider]??0)+1,a),{}))
  return <div className="fade-in">
    <div className="page-heading"><div><div className="eyebrow">WORKSPACE OVERVIEW</div><h1>Source collections, <em>understood.</em></h1><p>Discover complete containers. Identify their inner packages. Preserve every source relationship.</p></div><Link className="primary-action" to="/discover"><FolderOpen size={17}/> Inspect sources <ArrowUpRight size={16}/></Link></div>
    <div className="stats-row">
      <div className="metric-card"><div className="metric-top"><span>Logical containers</span><Boxes size={19}/></div><strong>{cs.length.toLocaleString()}</strong><small>Across all discovered sources</small></div>
      <div className="metric-card"><div className="metric-top"><span>Packages identified</span><Archive size={19}/></div><strong>{ps.length.toLocaleString()}</strong><small>Atomic, independently navigable units</small></div>
      <div className="metric-card"><div className="metric-top"><span>Selected to keep</span><PackageCheck size={19}/></div><strong>{kept.length.toLocaleString()}</strong><small>Eligible for platform publication</small></div>
      <div className="metric-card"><div className="metric-top"><span>Unresolved references</span><CircleAlert size={19}/></div><strong>{fs.length.toLocaleString()}</strong><small>Evidence-backed reconciliation findings</small></div>
    </div>
    <div className="two-columns">
      <section className="surface"><div className="surface-head"><div><h2>Recent containers</h2><p>Logical groups, not just archives or folders</p></div><Link className="quiet-link" to="/containers">View all <ChevronRight size={15}/></Link></div>
        {cs.length===0?<EmptyState title="No containers indexed" subtitle="Add an authorized source directory and run your first read-only scan." icon={<Boxes size={27}/>} />:
        <div className="items-list">{cs.slice(0,6).map(c=><div className="item-row" key={c.unit_id}><div className="source-square"><Archive size={19}/></div><div className="item-main"><strong>{c.export_key}</strong><small>{providers[c.provider]??c.provider} <span>·</span> {c.member_count} source members</small></div><div className="item-tail"><Tag tone={c.confidence==='verified'?'teal':'neutral'}>{c.confidence}</Tag><small><DateText value={c.indexed_at}/></small></div></div>)}</div>}
      </section>
      <section className="surface"><div className="surface-head"><div><h2>Source coverage</h2><p>Discovered container types</p></div><ShieldCheck size={17} className="quiet-icon"/></div>
        <div className="coverage-content">{groups.length===0?<EmptyState title="No source coverage yet" subtitle="The provider catalog will appear after discovery."/>:groups.map(([name,count],i)=><div key={name} className="coverage-row"><div className="coverage-label"><span className={'legend-dot legend-'+(i%5)}/><span>{providers[name]||name}</span><strong>{count}</strong></div><div className="coverage-track"><span style={{width:`${Math.max(6, count/Math.max(1,cs.length)*100)}%`}}/></div></div>)}
          <div className="source-note"><ShieldCheck size={17}/><p>Original source bytes are never rewritten during scanning or triage. All package membership is stored as linked metadata.</p></div>
        </div>
      </section>
    </div>
    <div className="foot-strap"><div className="strap-mark"><ShieldCheck size={18}/></div><div><strong>Preservation first.</strong><span>All sources remain intact. Keep decisions are reversible; publication is always a separate, explicit action.</span></div></div>
  </div>
}
