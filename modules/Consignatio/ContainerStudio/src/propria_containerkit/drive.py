"""Optional read-only Google Drive source adapter with parent-aware pagination.

Uses application default credentials / service account scopes provided at runtime.
The adapter NEVER creates, moves, deletes or shares Drive files.
"""
from __future__ import annotations
import contextlib
import io
import re
from typing import BinaryIO,Iterator
from .models import ObjectInfo
from .paths import safe_key

class GoogleDriveStorage:
    def __init__(self,folder_id:str,*,service=None,max_download_bytes:int=24_000_000):
        if not folder_id:raise ValueError('folder_id required')
        self.folder_id=folder_id
        self.max_download_bytes=max_download_bytes
        self._mapping={}
        self._metadata={}
        self.identity='gdrive-folder:'+folder_id
        if service is None:
            try:
                import google.auth
                from googleapiclient.discovery import build
            except ImportError as exc:
                raise RuntimeError('Install container-studio[drive] with ADC credentials') from exc
            credentials,_=google.auth.default(scopes=['https://www.googleapis.com/auth/drive.readonly'])
            service=build('drive','v3',credentials=credentials,cache_discovery=False)
        self.service=service

    def list(self,prefix:str='')->Iterator[ObjectInfo]:
        self._mapping={};self._metadata={}
        folders=[(self.folder_id,'')]
        while folders:
            parent,part=folders.pop(0)
            token=None
            while True:
                response=self.service.files().list(q=f"'{parent}' in parents and trashed=false",pageToken=token,
                    pageSize=1000,fields='nextPageToken,files(id,name,mimeType,size,modifiedTime,md5Checksum,webViewLink,parents)',supportsAllDrives=True,includeItemsFromAllDrives=True).execute()
                for obj in response.get('files',[]):
                    name=obj['name'];original=(part+'/'+name).lstrip('/')
                    if obj.get('mimeType')=='application/vnd.google-apps.folder':
                        folders.append((obj['id'],original))
                        continue
                    try:safe_key(original)
                    except ValueError:continue
                    key=original
                    if key in self._mapping:
                        # Preserve duplicates as distinct source occurrences, not overwrite.
                        p,sep,s=key.rpartition('.')
                        key=(p+'__driveid_'+obj['id'][:10]+sep+s) if sep else key+'__driveid_'+obj['id'][:10]
                    self._mapping[key]=obj['id'];self._metadata[key]=obj
                    if prefix and not (key==prefix or key.startswith(prefix.rstrip('/')+'/')):continue
                    yield ObjectInfo(uri='gdrive://'+obj['id'],key=key,size=int(obj.get('size') or 0),
                        modified_at=obj.get('modifiedTime'),metadata={'drive_id':obj['id'],'original_path':original,
                        'mime_type':obj.get('mimeType'),'hash_md5_hint':obj.get('md5Checksum'),'web_view':obj.get('webViewLink')})
                token=response.get('nextPageToken')
                if not token:break

    def stat(self,key:str)->ObjectInfo|None:
        if key not in self._mapping:
            list(self.list())
        obj=self._metadata.get(key)
        if not obj:return None
        return ObjectInfo('gdrive://'+obj['id'],key,int(obj.get('size') or 0),
            modified_at=obj.get('modifiedTime'),metadata={'drive_id':obj['id'],'original_path':obj['name']})

    @contextlib.contextmanager
    def open(self,key:str)->Iterator[BinaryIO]:
        info=self.stat(key)
        if info is None:raise FileNotFoundError(key)
        if info.size>self.max_download_bytes:raise ValueError('Google Drive source exceeds permitted bounded read; catalog-only or stage locally')
        data=self.service.files().get_media(fileId=self._mapping[key]).execute()
        if len(data)>self.max_download_bytes:raise ValueError('Oversized Drive response')
        with io.BytesIO(data) as f:yield f

    def write(self,key,body,length):
        raise PermissionError('Google Drive source adapter is read-only')
