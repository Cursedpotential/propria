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


def test_takeout_copy_counts_once_and_jobs_stay_apart(tmp_path):
    """A '(copy 1)' of a part is the same part; a different job number is a different export."""
    from propria_containerkit.grouping import group_containers
    keys = ['x/takeout-20250720T014513Z-1-001.zip', 'y/takeout-20250720T014513Z-1-001 (copy 1).zip',
            'x/takeout-20250720T014513Z-1-002.tgz', 'x/takeout-20250720T014513Z-2-001.zip']
    result = group_containers(keys, source_identity='t')
    keyed = {c.export_key: c for c in result.containers}
    assert set(keyed) == {'20250720T014513Z-1', '20250720T014513Z-2'}
    assert len(keyed['20250720T014513Z-1'].members) == 3


def test_a_takeout_stays_whole_with_sms_backups_and_phone_files_inside_it():
    """An extracted Takeout holding SMS backups and a phone-named file is one Takeout candidate (2026-11-17).

    The SMS and phone passes run after the Takeout pass and never pull a file out of it.
    Byline: Claude Code · Opus · 2026-11-17.
    """
    keys = ['Takeout/archive_browser.html', 'Takeout/Drive/SMS/sms-20250101000000.xml',
            'Takeout/Drive/SMS/calls-20250101000000.xml', 'Takeout/Drive/SMS/attachments/a.jpg',
            'Takeout/Drive/Calls/+18103533592.txt']
    result = group_containers(keys, source_identity='x', root_name='scan')
    assert [c.provider for c in result.containers] == ['google_takeout']
    assert sorted(result.containers[0].members) == sorted(keys) and not result.unassigned
    assert infer_provider(keys) == 'google_takeout'


def test_takeout_parts_beside_sms_backups_keep_their_own_candidates():
    """Takeout parts and SMS backups side by side: each keeps its own candidate container."""
    keys = ['takeout-20250604T201016Z-1-001.zip', 'takeout-20250604T201016Z-1-002.zip',
            'phone/sms-20250101000000.xml']
    result = group_containers(keys, source_identity='x', root_name='scan')
    by_provider = {c.provider: sorted(c.members) for c in result.containers}
    assert by_provider == {'google_takeout': keys[:2], 'sms_backup': ['phone/sms-20250101000000.xml']}
