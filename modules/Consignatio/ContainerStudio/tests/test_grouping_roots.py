"""Grouping regressions found live on vault/v1 (2026-11-04)."""
from propria_containerkit.grouping import group_containers, infer_provider

FB_ACTIVITY = ['Facebook Data Archive.html', 'ads_interests.html', 'facebook_reels_usage_information.html',
               'start_here.html', 'your_search_history.html']


def test_provider_named_root_anchors_on_the_folder():
    result = group_containers(FB_ACTIVITY, root_name='Facebook Data', source_identity='x')
    assert len(result.containers) == 1
    c = result.containers[0]
    assert (c.provider, c.export_key, c.identity_basis) == ('facebook', 'Facebook Data', 'provider_named_source_root')
    assert len(c.members) == 5 and not result.unassigned


def test_top_level_file_never_anchors_a_facebook_root():
    result = group_containers(FB_ACTIVITY, root_name='Misc', source_identity='x')
    assert all(c.export_key != 'facebook_reels_usage_information.html' for c in result.containers)
    assert [c.provider for c in result.containers] == ['generic']


def test_claude_settings_folder_is_unclassified_not_snapchat():
    keys = ['memories/note.md', 'settings.local.json', 'settings.local-Cursed-WS.json']
    assert infer_provider(keys) == 'generic'
    result = group_containers(keys, root_name='.claude', source_identity='x')
    assert [(c.provider, c.export_key, c.identity_basis) for c in result.containers] == [
        ('generic', '.claude', 'no_provider_signature')]


def test_real_snapchat_markers_still_detect():
    assert infer_provider(['json/chat_history.json', 'memories/memories.html']) == 'snapchat'
    assert infer_provider(['mydata~123/json/account.json']) == 'snapchat'


def test_same_number_in_two_export_forms_is_linked(tmp_path):
    """A +number transcript set and an iMessage export folder for the same number point at each other."""
    from propria_containerkit.engine import discover
    from propria_containerkit.storage import LocalStorage
    (tmp_path / '+18102689630.txt').write_text('hello', encoding='utf-8')
    folder = tmp_path / 'Messages with Katrina' / 'imessage exports' / '+18102689630'
    folder.mkdir(parents=True)
    (folder / 'messages.html').write_text('<html></html>', encoding='utf-8')
    report = discover(LocalStorage(tmp_path), root_name='Phone Records')
    phones = [c for c in report.containers if c.export_key == '+18102689630']
    assert len(phones) == 2
    links = [f for f in report.unresolved if f['code'] == 'same_number_other_container']
    assert {f['container_id'] for f in links} == {c.id for c in phones}
    assert any(r['type'] == 'SAME_CONVERSATION_CANDIDATE' for r in report.relationships)


def test_takeout_parts_group_by_timestamp_and_list_missing(tmp_path):
    """All parts sharing a Takeout timestamp are one container; gaps up to the highest part are listed."""
    import zipfile
    from propria_containerkit.engine import discover
    from propria_containerkit.storage import LocalStorage
    (tmp_path / 'a').mkdir(); (tmp_path / 'b').mkdir()
    for folder, n in (('a', 1), ('a', 2), ('b', 4)):
        with zipfile.ZipFile(tmp_path / folder / f'takeout-20250821T181249Z-1-{n:03d}.zip', 'w') as z:
            z.writestr(f'Takeout/Mail/part{n}.mbox', 'x')
    report = discover(LocalStorage(tmp_path), root_name='vault')
    takeouts = [c for c in report.containers if c.provider == 'google_takeout']
    assert len(takeouts) == 1 and takeouts[0].export_key == '20250821T181249Z-1'
    assert len(takeouts[0].members) == 3
    meta = takeouts[0].metadata['takeout_parts'][0]
    assert meta['parts_found'] == 3 and meta['folders'] == ['a', 'b'] and meta['account_confirmed'] is False
    assert {s['part'] for s in meta['suspect_parts']} == {1, 2, 4}  # test zips are tiny
    assert any(f['code'] == 'takeout_account_unconfirmed' for f in report.unresolved)
    missing = [f for f in report.unresolved if f['code'] == 'takeout_parts_missing']
    assert missing and missing[0]['filenames'] == ['takeout-20250821T181249Z-1-003.zip']
    assert any(p.group_key == 'Mail' for p in report.packages)


def test_takeout_copy_counts_once_and_jobs_stay_apart(tmp_path):
    """A '(copy 1)' of a part is the same part; a different job number is a different export."""
    from propria_containerkit.grouping import group_containers
    keys = ['x/takeout-20250720T014513Z-1-001.zip', 'y/takeout-20250720T014513Z-1-001 (copy 1).zip',
            'x/takeout-20250720T014513Z-1-002.tgz', 'x/takeout-20250720T014513Z-2-001.zip']
    result = group_containers(keys, source_identity='t')
    keyed = {c.export_key: c for c in result.containers}
    assert set(keyed) == {'20250720T014513Z-1', '20250720T014513Z-2'}
    assert len(keyed['20250720T014513Z-1'].members) == 3
