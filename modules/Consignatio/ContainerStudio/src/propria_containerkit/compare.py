"""Cross-export record fingerprint comparisons without conflating distinct originals."""
from __future__ import annotations
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


def fingerprint_message(record:dict,*,provider:str)->str:
    if provider=='snapchat':
        fields=['From','Created(microseconds)','Media Type','Content','IsSender','Media IDs']
    elif provider=='facebook':fields=['sender_name','timestamp_ms','content','photos','videos','audio_files','files','reactions']
    else:fields=sorted(record)
    payload={k:record.get(k) for k in fields}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,default=str,separators=(',',':')).encode()).hexdigest()


def compare_message_docs(left:dict,right:dict,*,provider:str='snapchat')->dict:
    """Compare username-keyed Snapchat JSON or Facebook transcript message arrays.

    Source files untouched; record identity is a reproducible *candidate*
    fingerprint, not a provider-guaranteed immutable message ID.
    """
    if provider=='facebook':
        left={'thread':left.get('messages',[])};right={'thread':right.get('messages',[])}
    all_keys=sorted(set(left)|set(right))
    result=[];total=[0,0,0]
    for k in all_keys:
        a=left.get(k,[]);b=right.get(k,[])
        if not isinstance(a,list) or not isinstance(b,list):continue
        ca=Counter(fingerprint_message(m,provider=provider) for m in a if isinstance(m,dict))
        cb=Counter(fingerprint_message(m,provider=provider) for m in b if isinstance(m,dict))
        overlap=sum((ca&cb).values());only_a=sum((ca-cb).values());only_b=sum((cb-ca).values())
        total[0]+=overlap;total[1]+=only_a;total[2]+=only_b
        result.append({'group_key':k,'left_records':len(a),'right_records':len(b),
                       'overlap_candidate':overlap,'only_left':only_a,'only_right':only_b,
                       'status':'overlap' if overlap else ('left_only' if a else 'right_only')})
    return {'provider':provider,'fingerprint_basis':'selected_native_message_fields_sha256',
            'identity_status':'candidate_content_comparison_not_account_proof',
            'groups':result,'group_count':len(result),'shared_records':total[0],
            'only_left':total[1],'only_right':total[2],
            'note':'Later export may not be more complete; differences do not prove deletion.'}


def compare_json_files(left:str|Path,right:str|Path,*,provider:str='snapchat')->dict:
    with open(left,encoding='utf-8-sig') as f:a=json.load(f)
    with open(right,encoding='utf-8-sig') as f:b=json.load(f)
    return compare_message_docs(a,b,provider=provider)
