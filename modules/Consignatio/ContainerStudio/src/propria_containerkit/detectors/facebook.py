"""Facebook/Meta Messenger JSON and HTML as separate, atomic conversation packages."""
from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
import re
from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
from .base import uri

THREAD=re.compile(r'(^|/)(?:inbox|archived_threads|filtered_threads|message_requests)/([^/]+)/',re.I)
MESSAGE=re.compile(r'(?:message|messages)[_-]?\d*\.(json|html?)$',re.I)
MEDIA_DIRS={'photos','videos','audio','gifs','files','stickers'}

class FacebookDetector:
    name='facebook'
    version='1.0.0'
    capabilities={'package_kinds':['human_conversation'],'separate_representations':['html','json','media_fragment'],
                  'attachment_directories':sorted(MEDIA_DIRS),'auto_rules':False}

    def detect(self,container,reader):
        grouped=defaultdict(lambda: defaultdict(list));issues=[];packages=[]
        for path in container.members:
            m=THREAD.search('/'+path)
            if not m:continue
            # group by exact native thread folder, with exported location in key
            name=m.group(2)
            suffix=PurePosixPath(path).suffix.lower()
            base=PurePosixPath(path).name
            if MESSAGE.match(base):rep='json' if suffix=='.json' else 'html'
            elif any(t in path.lower().split('/') for t in MEDIA_DIRS):rep='media'
            else:rep='other'
            grouped[name][rep].append(path)
        for name, reps in sorted(grouped.items()):
            media=[]
            for path in sorted(reps.get('media',[])):
                media.append(PackageMember(uri(reader,path),'attachment',path))
            for rep in ('json','html'):
                paths=sorted(reps.get(rep,[]))
                if not paths:continue
                members=[PackageMember(uri(reader,x),'transcript_'+rep,x) for x in paths]
                members+=media
                observations=[];participants=set();title=None;native_paths=set();msg_count=0
                if rep=='json':
                    for path in paths:
                        try:
                            data=reader.json(path)
                            if not isinstance(data,dict):raise ValueError('Expected Facebook message JSON object')
                            participants.update(x.get('name','') for x in data.get('participants',[]) if isinstance(x,dict))
                            native_paths.add(data.get('thread_path') or '')
                            title=data.get('title') or title
                            if isinstance(data.get('messages'),list):msg_count+=len(data['messages'])
                        except Exception as exc:observations.append({'code':'json_segment_unreadable','path':path,'detail':str(exc)})
                identity={'thread_folder':name,'native_thread_paths':sorted(x for x in native_paths if x),'participants':sorted(x for x in participants if x),'title':title,'account_id':container.account_id}
                pkg=Package(id=stable_id('pkg',container.id,'facebook',name,rep),container_id=container.id,
                    kind='human_conversation',group_key=name,confidence='probable',members=members,
                    representation=rep,identity=identity,
                    stats={'transcript_segments':len(paths),'message_count':msg_count if rep=='json' else None,'media_file_occurrences':len(media)},
                    evidence=[Evidence('native_messenger_thread_folder',paths[0],name,.9)],unresolved=observations)
                packages.append(pkg);issues+=observations
            if not reps.get('json') and not reps.get('html') and reps.get('media'):
                pkg=Package(id=stable_id('pkg',container.id,'facebook',name,'fragment'),container_id=container.id,
                    kind='human_conversation',group_key=name,confidence='candidate',members=media,
                    representation='media_fragment',identity={'thread_folder':name,'account_id':container.account_id},
                    stats={'media_file_occurrences':len(media)},evidence=[Evidence('thread_folder_with_only_media',media[0].path,name,.6)],
                    unresolved=[{'code':'transcript_not_found_in_scoped_source','scoped':True}])
                packages.append(pkg)
                issues.append({'code':'media_only_fragment','thread_folder':name,'container_id':container.id,'scoped':True})
            # Don't infer missing HTML from unequal JSON/HTML segment counts.
            variants=[p for p in packages if p.group_key==name]
            if len(variants)>1:
                for first in variants:
                    first.relationships.extend({'type':'SAME_CONVERSATION','from':first.id,'to':other.id,
                         'confidence':'candidate','basis':'same thread folder; versions not compared'}
                        for other in variants if other.id!=first.id)
        if not grouped:
            issues.append({'code':'no_message_threads','scoped':True,'member_count':len(container.members),
                'detail':'No messages/inbox, archived_threads, filtered_threads or message_requests folder in this '
                         'scope; it holds account activity pages only. Messenger threads are in a different download.'})
        return packages,issues
