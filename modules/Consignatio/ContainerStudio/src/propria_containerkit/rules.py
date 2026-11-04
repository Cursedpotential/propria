"""Operator-governed scoped detector drafts; no global autoactivation."""
from __future__ import annotations
import re
from pathlib import PurePosixPath
from .models import DetectorDraft,Evidence
from .paths import stable_id


def propose_rule(positive:list[str],negative:list[str],*,provider:str='unknown',scope:str='package')->DetectorDraft:
    if not positive:raise ValueError('At least one positive example is required')
    suffixes={PurePosixPath(s).suffix for s in positive}
    suffix=next(iter(suffixes)) if len(suffixes)==1 else ''
    shared=set(PurePosixPath(positive[0]).parts)
    for p in positive[1:]:shared&=set(PurePosixPath(p).parts)
    shared={s for s in shared if all(s not in n.split('/') for n in negative)}
    contains=sorted(shared,key=len,reverse=True)[:4]
    pattern=r'.*'+re.escape(suffix)+r'$' if suffix else None
    draft=DetectorDraft(id=stable_id('rule',provider,*sorted(positive),*sorted(negative)),scope=scope,
      provider=provider,path_regex=pattern,path_contains=contains,
      evidence=[Evidence('positive_negative_examples','operator_examples',str(len(positive))+' positives / '+str(len(negative))+' negatives',.5)],
      selected_samples=positive,negative_samples=negative)
    if any(matches_rule(draft,n) for n in negative):
        draft.evidence.append(Evidence('negative_conflict','examples','draft matches excluded examples',.3))
    return draft


def matches_rule(rule:DetectorDraft,path:str)->bool:
    if rule.path_regex and not re.search(rule.path_regex,path):return False
    if any(x not in path.split('/') for x in rule.path_contains):return False
    return True


def test_rule(rule:DetectorDraft)->dict:
    good=sum(matches_rule(rule,p) for p in rule.selected_samples)
    bad=sum(matches_rule(rule,n) for n in rule.negative_samples)
    return {'id':rule.id,'positives_matched':good,'positives_total':len(rule.selected_samples),
      'negatives_misclassified':bad,'negatives_total':len(rule.negative_samples),
      'ready_for_review':good==len(rule.selected_samples) and bad==0}


def approve_rule(rule:DetectorDraft,*,actor:str,reason:str)->DetectorDraft:
    if not actor or not reason:raise ValueError('Explicit approver and scope reason required')
    result=test_rule(rule)
    if not result['ready_for_review']:raise ValueError('Draft has failed positive/negative fixture checks')
    if rule.status!='draft':raise ValueError('Only pending drafts may be approved')
    rule.status='approved';rule.version='1.0.0'
    rule.approval={'actor':actor,'reason':reason,'scope':rule.scope}
    return rule
