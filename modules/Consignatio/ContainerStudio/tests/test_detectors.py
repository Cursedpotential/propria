"""Detector behaviour on the shared fixtures.

HARD RULE (Matt, 2026-11-16; docs/OWNER-RULES.md): detectors only detect; one export is one whole package. These
tests were rewritten for it by Claude Code · Opus 5.5 · 2026-11-16 (task S5): the per-thread, per-section,
per-product and per-counterpart assertions are gone; each export now yields one package with every file whole.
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


def test_snapchat_one_package_with_sections_and_index_coverage(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert len(report.containers)==1
    c=report.containers[0]
    assert c.account_id=='account_one'
    assert len(report.packages)==1
    pkg=report.packages[0]
    assert sorted(m.path for m in pkg.members)==sorted(c.members)
    assert all(m.record_pointer is None for m in pkg.members)
    assert {'chat_history_json','chat_history_html','snap_history_json','memories_html'}<=set(pkg.identity['fingerprint']['sections'])
    assert 'counterparts' not in pkg.stats
    assert any(x['code']=='subpages_unresolved_in_scope' and x['unresolved_count']==1 for x in report.unresolved)
    memories=next(x for x in report.unresolved if x['code']=='memories_index_coverage')
    assert (memories['expected_count'],memories['present_count'],memories['unresolved_count'])==(2,1,1)


def test_snapchat_nul_html_flagged(snapchat_files):
    (snapchat_files/'memories'/'memories.html').write_bytes(b'\0'*100)
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    assert any(x['code']=='memories_index_unreadable' for x in report.unresolved)
    assert len(report.packages)==1


def test_facebook_one_package_per_export_names_only(facebook_files):
    report=discover(LocalStorage(facebook_files),provider='facebook')
    assert len(report.containers)==1
    assert len(report.packages)==1
    p=report.packages[0]
    assert sorted(m.path for m in p.members)==sorted(report.containers[0].members)
    assert p.representation=='mixed' and p.kind=='human_conversation'
    assert p.stats['thread_folders']==2
    assert p.stats['thread_folders_with_json']==1 and p.stats['thread_folders_with_html']==1
    roles={m.role for m in p.members}
    assert {'transcript_json','transcript_html','attachment'}<=roles
    # The media-only flags stay, from folder names alone.
    assert any(x['code']=='media_only_fragment' and x['thread_folder']=='orphan_456' for x in report.unresolved)
    assert any(x['code']=='transcript_not_found_in_scoped_source' for x in p.unresolved)
    assert 'participants' not in p.identity and 'message_count' not in p.stats


def test_takeout_index_across_two_zip_parts(takeout_files):
    report=discover(LocalStorage(takeout_files),provider='google_takeout')
    assert len(report.containers)==1
    c=report.containers[0]
    assert len(c.archives)==2
    assert c.metadata['expected_indexed_entries']==1
    assert not any(x['code']=='takeout_export_index_unresolved' for x in report.unresolved)
    assert len(report.packages)==1
    pkg=report.packages[0]
    assert sorted(m.path for m in pkg.members)==sorted(c.members)
    assert all(m.record_pointer is None and m.role=='takeout_part' for m in pkg.members)
    assert pkg.identity['products']==['Drive']


def test_source_identity_affects_container_id(phone_files,tmp_path):
    keys=['+19062044529.zip','+19062044529.txt']
    a=group_containers(keys,provider='phone',source_identity='file:///rootA')
    b=group_containers(keys,provider='phone',source_identity='file:///rootB')
    assert a.containers[0].id!=b.containers[0].id


def test_roster_without_message_bodies(snapchat_files):
    report=discover(LocalStorage(snapchat_files),provider='snapchat')
    rows=roster(report)
    # One row per conversation package; no usernames are parsed out of the export any more.
    assert [x['group_key'] for x in rows]==[report.packages[0].group_key]
    assert 'hello' not in json.dumps(rows) and 'alice' not in json.dumps(rows)
