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
