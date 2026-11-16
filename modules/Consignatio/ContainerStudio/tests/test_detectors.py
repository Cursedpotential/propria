"""Detector behaviour on the shared fixtures.

HARD RULES (Matt, 2026-11-16 02:05; docs/OWNER-RULES.md): never split a file; dependent files stay with their file.
Candidate packages follow dependency boundaries read from names: a Facebook thread folder with its media, a Snapchat
file or folder with its dependents, a whole Takeout ZIP part. No record is parsed. Rewritten by Claude Code · Opus
5.5 · 2026-11-16 (S5: no record parse; S5b: dependency-boundary candidates).
"""
from __future__ import annotations
import json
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
    # Every file of the set stays in the one package, whole; nothing points inside the ZIP.
    assert sorted(m.path for m in p.members)==sorted(c.members)
    assert all(m.record_pointer is None for m in p.members)
    assert p.stats['attachment_files']==19 and p.stats['zip_entries']==20
    archive=next(m for m in p.members if m.role=='source_zip')
    assert 'archive_members' not in archive.metadata
    assert next(m for m in p.members if m.path.endswith('BooBoo.pdf')).role=='companion'
    assert any('BooBoo.pdf' in x for x in next(i['paths'] for i in report.unresolved if i['code']=='candidate_companions'))
    assert any(m.role=='html_index' and '.trash/index.html' in m.path for m in p.members)
    assert p.identity['fingerprint']['files']==24


def test_phone_keep_is_explicit(phone_files):
    a=discover(LocalStorage(phone_files),provider='phone')
    b=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
    assert a.packages[0].selection=='pending' and b.packages[0].selection=='keep'


def test_snapchat_packages_by_dependency_and_index_coverage(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert len(report.containers)==1
    c=report.containers[0]
    assert c.account_id=='account_one'
    assert len(report.packages)==8
    assert sorted(m.path for p in report.packages for m in p.members)==sorted(c.members)
    assert all(m.record_pointer is None for p in report.packages for m in p.members)
    by_key={p.group_key:p for p in report.packages}
    assert by_key['json/chat_history.json'].identity['fingerprint']['sections']==['chat_history_json']
    assert by_key['html/chat_history.html'].stats['subpages']==1
    assert all('counterparts' not in p.stats for p in report.packages)
    # The section in JSON and in HTML are separate packages, linked as a candidate.
    pair={by_key['html/chat_history.html'].id,by_key['json/chat_history.json'].id}
    assert any(r['type']=='SAME_SECTION_CANDIDATE' and {r['from'],r['to']}==pair
               for p in report.packages for r in p.relationships)
    assert any(x['code']=='subpages_unresolved_in_scope' and x['unresolved_count']==1 for x in report.unresolved)
    assert by_key['html/chat_history.html'].unresolved[0]['code']=='subpages_unresolved_in_scope'
    memories=next(x for x in report.unresolved if x['code']=='memories_index_coverage')
    assert (memories['expected_count'],memories['present_count'],memories['unresolved_count'])==(2,1,1)


def test_snapchat_nul_html_flagged(snapchat_files):
    (snapchat_files/'memories'/'memories.html').write_bytes(b'\0'*100)
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert any(x['code']=='memories_index_unreadable' for x in report.unresolved)
    assert len(report.packages)==8


def test_facebook_one_package_per_thread_folder_names_only(facebook_files):
    report=discover(LocalStorage(facebook_files),provider='facebook')
    assert len(report.containers)==1
    by_key={p.group_key:p for p in report.packages}
    assert set(by_key)=={'alice_thread_123','orphan_456'}
    alice,orphan=by_key['alice_thread_123'],by_key['orphan_456']
    assert alice.representation=='mixed' and alice.kind=='human_conversation'
    assert alice.stats['transcript_json_files']==9 and alice.stats['transcript_html_files']==5
    assert alice.stats['media_files']==5
    assert {m.role for m in alice.members}=={'transcript_json','transcript_html','attachment'}
    assert alice.identity['thread_path']=='your_facebook_activity/messages/inbox/alice_thread_123'
    # A media-only thread folder is still its own package, flagged from folder names alone.
    assert orphan.representation=='media_fragment' and orphan.confidence=='candidate'
    assert any(x['code']=='media_only_fragment' and x['thread_folder']=='orphan_456' for x in report.unresolved)
    assert any(x['code']=='transcript_not_found_in_scoped_source' for x in orphan.unresolved)
    assert 'participants' not in alice.identity and 'message_count' not in alice.stats


def test_takeout_index_across_two_zip_parts(takeout_files):
    report=discover(LocalStorage(takeout_files),provider='google_takeout')
    assert len(report.containers)==1
    c=report.containers[0]
    assert len(c.archives)==2
    assert c.metadata['expected_indexed_entries']==1
    assert not any(x['code']=='takeout_export_index_unresolved' for x in report.unresolved)
    # Each ZIP part is one whole package; the products inside are names, not members.
    assert len(report.packages)==2
    assert all(len(p.members)==1 and p.members[0].record_pointer is None and p.members[0].role=='takeout_part'
               for p in report.packages)
    products={p.group_key:p.identity['products'] for p in report.packages}
    assert products=={'takeout-20250101T000000Z-1-001.zip':[],'takeout-20250101T000000Z-1-002.zip':['Drive']}


def test_source_identity_affects_container_id(phone_files,tmp_path):
    keys=['+19062044529.zip','+19062044529.txt']
    a=group_containers(keys,provider='phone',source_identity='file:///rootA')
    b=group_containers(keys,provider='phone',source_identity='file:///rootB')
    assert a.containers[0].id!=b.containers[0].id


def test_roster_without_message_bodies(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    rows=roster(report)
    # One row per conversation package (chat history JSON and HTML); no usernames are parsed out of the export.
    assert [x['group_key'] for x in rows]==['html/chat_history.html','json/chat_history.json']
    assert 'hello' not in json.dumps(rows) and 'alice' not in json.dumps(rows)
