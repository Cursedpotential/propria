"""Bulk Keep/Exclude/Review/Priority with group-chat safeguards and audit receipts."""
from __future__ import annotations
from collections import defaultdict
from typing import Any
from .models import DiscoveryReport

ACTIONS=('keep','exclude','priority','review')


def _labels(pkg)->set[str]:
    return ({p.casefold() for p in pkg.identity.get('participants',[]) if p}|
         {x['display_name'].casefold() for x in pkg.identity.get('friend_name_signals',[]) if x.get('display_name')})


def apply_triage(report:DiscoveryReport, decisions:dict[str,Any],*,actor:str='operator')->list[dict]:
    """Apply scoped decisions, never changing any source files.

    Input shape: {'keep':{'counterparts':['bob'],'people':['Alice']},
    'exclude':..., 'overrides':{'group_thread':'keep'}}. Person matches NEVER
    automatically include a group chat with >2 known participants.
    """
    if not actor:raise ValueError('actor required for reviewable triage decisions')
    overrides={str(k).casefold():v for k,v in (decisions.get('overrides') or {}).items()}
    if any(v not in ACTIONS for v in overrides.values()):raise ValueError('Unknown override action')
    matches=defaultdict(set)
    audit=[]
    for action in ACTIONS:
        entry=decisions.get(action) or {}
        if not isinstance(entry,dict):raise ValueError('Triage action requires counterparts/people object')
        counterparts={x.casefold() for x in entry.get('counterparts',[]) if isinstance(x,str)}
        people={x.casefold() for x in entry.get('people',[]) if isinstance(x,str)}
        for pkg in report.packages:
            if pkg.kind!='human_conversation':continue
            explicit=pkg.group_key.casefold() in counterparts
            participants=pkg.identity.get('participants',[])
            # person-level matches in group chats require exact thread override
            person=bool(people.intersection(_labels(pkg))) and len(participants)<=2
            if explicit or person:matches[pkg.id].add(action)
    for pkg in report.packages:
        if pkg.kind!='human_conversation':continue
        override=overrides.get(pkg.group_key.casefold())
        choices=matches.get(pkg.id,set())
        if len(choices)>1 and not override:raise ValueError('Contradictory selections for '+pkg.group_key+': '+str(choices))
        chosen=override or next(iter(choices),None)
        if not chosen:continue
        old=pkg.selection;pkg.selection=chosen
        audit.append({'actor':actor,'package_id':pkg.id,'group_key':pkg.group_key,
            'previous':old,'new':chosen,'scope':'container:'+pkg.container_id,
            'basis':'explicit_thread_override' if override else 'selection_rule',
            'reversible':True,'source_files_changed':False})
    report.relationships.extend({'type':'TRIAGE_DECISION','decision':x} for x in audit)
    return audit
