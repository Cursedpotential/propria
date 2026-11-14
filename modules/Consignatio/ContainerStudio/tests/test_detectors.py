from __future__ import annotations
import json
from pathlib import Path
from propria_containerkit.engine import discover,roster
from propria_containerkit.storage import LocalStorage
from propria_containerkit.grouping import group_containers


def test_phone_one_entire_container_one_inner_package(phone_files):
    report=discover(LocalStorage(phone_files),provider='phone')
    assert len(report.containers)==1
    assert len(report.packages)==1
    c,p=report.containers[0],report.packages[0]
    assert len(c.members)==24 # zip txt pdf + 19 PNG + index + BooBoo = 24
    assert '+19062044529.zip' in c.members
    assert '+19062044529.txt' in c.members
    assert '+19062044529.pdf' in c.members
    assert 'other-legal.pdf' not in c.members
    assert p.kind=='human_conversation'
    assert p.stats['extracted_attachments']==19
    assert p.stats['zip_filename_size_matches']==19
    assert p.stats['attachments_referenced_by_txt']==19
    assert all(m.record_pointer is None for m in p.members)
    archive=next(m for m in p.members if m.role=='source_zip')
    assert len(archive.metadata['archive_members'])==20
    assert any(m['role']=='archive_html' and m['record_pointer']=='zip:/index.html'
               for m in archive.metadata['archive_members'])
    assert any('BooBoo.pdf' in x for x in next(i['paths'] for i in p.unresolved if i['code']=='candidate_companions'))
    assert any(m.role=='html_index' and '.trash/index.html' in m.path for m in p.members)


def test_phone_keep_is_explicit(phone_files):
    a=discover(LocalStorage(phone_files),provider='phone')
    b=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
    assert a.packages[0].selection=='pending' and b.packages[0].selection=='keep'


def test_snapchat_json_record_pointer_and_index_links(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert len(report.containers)==1
    assert report.containers[0].account_id=='account_one'
    chat=[p for p in report.packages if p.kind=='human_conversation']
    assert len(chat)==2 # chat_history.json (alice, bob); chat_history.html with alice's page — one package per file
    chat_json=next(x for x in chat if x.representation=='json')
    assert chat_json.group_key=='chat_history' and len(chat_json.members)==1
    assert chat_json.members[0].record_pointer is None
    assert 'json/chat_history.json' in chat_json.members[0].path
    alice=next(c for c in chat_json.stats['counterparts'] if c['username']=='alice')
    assert alice['friend_name_signals'][0]['display_name']=='Alice'
    assert {c['username'] for c in chat_json.stats['counterparts']}=={'alice','bob'}
    alice_json=chat_json
    assert any(x['code']=='subpages_unresolved_in_scope' and x['unresolved_count']==1 for x in report.unresolved)
    memory=next(x for x in report.packages if x.kind=='media_collection')
    assert memory.stats['expected_count']==2
    assert memory.stats['present_in_scope']==1
    assert memory.stats['unresolved_in_scope']==1
    assert any(x['type']=='SAME_CONVERSATION' for x in alice_json.relationships)


def test_snapchat_nul_html_flagged(snapchat_files):
    (snapchat_files/'memories'/'memories.html').write_bytes(b'\0'*100)
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert any(x['code']=='memories_index_unreadable' for x in report.unresolved)
    assert not any(p.kind=='media_collection' for p in report.packages)


def test_facebook_separate_html_json_no_false_missing(facebook_files):
    report=discover(LocalStorage(facebook_files),provider='facebook')
    assert len(report.containers)==1
    thread=[p for p in report.packages if p.group_key=='alice_thread_123']
    assert len(thread)==2
    assert {p.representation for p in thread}=={'html','json'}
    assert next(p for p in thread if p.representation=='json').stats['transcript_segments']==9
    assert next(p for p in thread if p.representation=='html').stats['transcript_segments']==5
    assert all(p.stats['media_file_occurrences']==5 for p in thread)
    assert not any(x.get('code','').startswith('missing_html') for x in report.unresolved)
    fragment=next(p for p in report.packages if p.group_key=='orphan_456')
    assert fragment.representation=='media_fragment'
    assert fragment.confidence=='candidate'


def test_takeout_index_across_two_zip_parts(takeout_files):
    report=discover(LocalStorage(takeout_files),provider='google_takeout')
    assert len(report.containers)==1
    c=report.containers[0]
    assert len(c.archives)==2
    assert c.metadata['expected_indexed_entries']==1
    assert not any(x['code']=='takeout_export_index_unresolved' for x in report.unresolved)
    pkg=next(p for p in report.packages if p.group_key=='Drive')
    assert any(m.record_pointer=='zip:/Takeout/Drive/important.txt' for m in pkg.members)


def test_source_identity_affects_container_id(phone_files,tmp_path):
    keys=['+19062044529.zip','+19062044529.txt']
    a=group_containers(keys,provider='phone',source_identity='file:///rootA')
    b=group_containers(keys,provider='phone',source_identity='file:///rootB')
    assert a.containers[0].id!=b.containers[0].id


def test_roster_without_message_bodies(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    rows=roster(report)
    assert {x['group_key'] for x in rows}=={'alice','bob'}
    assert 'hello' not in json.dumps(rows)
