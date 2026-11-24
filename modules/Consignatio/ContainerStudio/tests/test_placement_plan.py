"""Exercise placement manifest safety with explicit synthetic metadata, without mocks.

> _Byline: layout fixture without uncompressed/ (owner 2026-11-13 "No subfolders"): Claude Code · Opus 5.5 · 2026-11-13_
"""
import copy

import pytest

from propria_containerkit.membership import MembershipError, fingerprint
from propria_containerkit.placement import (
    VOLUME_NAME,
    VOLUME_ROOT,
    build_plan,
    validate_publication,
)


def fixture_bundle():
    """Return synthetic accepted associations, including two references to one object."""
    source = {"source_locator": "b2://salem-data/archive/placement-tests/source.json",
              "provider_version": "fixture-version", "size": 5, "source_occurrence_id": "fixture-source",
              "source_version_id": "fixture-version", "internal_locator": {"kind": "json_pointer", "value": "/0"}}
    # Two record pointers into one file of one package; the package stores its folder (adopted since 2026-11-23).
    associations = [{"association_id": f"a{index}", "package_id": "p0", "source": copy.deepcopy(source),
                     "decision": "include", "container_relative_path": "PKG-ONE/source.json"}
                    for index in range(2)]
    packages = [{"package_id": "p0", "package_revision": 1,
                 "definition": {"id": "p0", "group_key": "PKG-ONE", "folder": "PKG-ONE"}}]
    bundle = {"contract": "container-studio.membership/v1", "container_id": "fixture-container",
              "membership_revision": 2, "membership_revision_id": "fixture-revision",
              "membership_digest": "fixture-digest", "packages": packages, "included_associations": associations,
              "exclusions_ref": "fixture-revision"}
    return bundle | {"manifest_digest": fingerprint(bundle)}


def volume():
    """Return the declared external destination, with synthetic registration ID."""
    return {"full_name": VOLUME_NAME, "storage_location": VOLUME_ROOT + "/",
            "volume_type": "EXTERNAL", "volume_id": "fixture-volume"}


def rehash(bundle):
    """Bind intentional test mutations to a fresh metadata manifest digest."""
    bundle["manifest_digest"] = fingerprint({k: v for k, v in bundle.items() if k != "manifest_digest"})
    return bundle


def test_shared_object_copies_once_and_preserves_identity_and_exclusions():
    bundle = fixture_bundle()
    excluded = [{"association_id": "excluded", "decision": "exclude"}]
    before = copy.deepcopy(bundle)
    plan = build_plan(bundle, "tests/fixture-container", volume(), excluded)
    assert plan["counts"] == {"objects": 1, "bytes": 5, "associations": 2, "excluded": 1}
    assert plan["members"][0]["association_ids"] == ["a0", "a1"]
    assert plan["members"][0]["source_refs"][0]["internal_locator"]["value"] == "/0"
    assert plan["members"][0]["destination"].endswith("tests/fixture-container/PKG-ONE/source.json")
    assert plan["members"][0]["package_id"] == "p0" and plan["members"][0]["package_folder"] == "PKG-ONE"
    assert plan["exclusions"] == excluded and plan["source_files_modified"] is False
    assert plan["source_removal"] == "hidden_after_verify_publish_relocate"  # a placement is a move (2026-11-23)
    assert bundle == before


def test_index_resolution_preserves_legacy_occurrence_and_searches_outside_old_prefixes():
    bundle = fixture_bundle()
    for association in bundle["included_associations"]:
        association["source"].update(observation_id="observed", provider_version=None,
                                     source_locator="file:///retired-mount/source.json")
    rehash(bundle)
    before = copy.deepcopy(bundle)
    indexed = {"bucket": "salem-data", "key": "another-corpus/source.json",
               "object_version_id": "indexed-version", "size": 5, "catalog_version": 5}
    plan = build_plan(bundle, "fixture", volume(), [], {"observed": indexed})
    assert plan["counts"]["objects"] == 1
    member = plan["members"][0]
    assert member["key"] == indexed["key"]
    assert member["b2_version"] == "indexed-version"
    assert member["source_refs"][0]["source_locator"] == "file:///retired-mount/source.json"
    assert member["indexed_source"] == indexed
    assert bundle == before


@pytest.mark.parametrize("directory", ["", "/absolute", "../escape", "safe/../escape", "safe//empty",
                                       "safe/%2e%2e/escape", "safe\\escape", "C:/escape", ".propria/test",
                                       "safe/.propria/secret", "safe/%2epropria/secret"])
def test_unsafe_directory_is_rejected(directory):
    with pytest.raises(MembershipError):
        build_plan(fixture_bundle(), directory, volume(), [])


@pytest.mark.parametrize("field,value", [("volume_type", "MANAGED"), ("full_name", "other.volume"),
                                         ("storage_location", VOLUME_ROOT + "-sibling"), ("volume_id", "")])
def test_changed_registered_destination_is_rejected(field, value):
    with pytest.raises(MembershipError, match="destination differs"):
        build_plan(fixture_bundle(), "fixture", volume() | {field: value}, [])


@pytest.mark.parametrize("field,value", [("provider_version", None), ("provider_version", "null"), ("provider_version", 1),
                                         ("size", -1), ("size", True), ("size", "5"),
                                         ("source_locator", "b2://other/key"),
                                         ("source_locator", "b2://salem-data/archive/key?version=other")])
def test_unpinned_or_out_of_scope_sources_are_rejected(field, value):
    bundle = fixture_bundle()
    bundle["included_associations"][0]["source"][field] = value
    with pytest.raises(MembershipError):
        build_plan(rehash(bundle), "fixture", volume(), [])


@pytest.mark.parametrize("locator,accepted", [("b2://salem-data/consignatio/placement-tests/source.json", True),
                                              ("b2://salem-data/vault/placement-tests/source.json", False)])
def test_recorded_legacy_consignatio_sources_still_place(locator, accepted):
    """Candidates recorded before the 2026-11-12 rename keep their consignatio/ key and old version id."""
    bundle = fixture_bundle()
    for association in bundle["included_associations"]:
        association["source"]["source_locator"] = locator
    if accepted:
        build_plan(rehash(bundle), "fixture", volume(), [])
    else:
        with pytest.raises(MembershipError, match="outside the configured Case Vault"):
            build_plan(rehash(bundle), "fixture", volume(), [])


def test_distinct_same_name_objects_require_explicit_layout():
    bundle = fixture_bundle()
    # Same file name in another folder (a destination may never rename a file; task studio, 2026-11-16).
    bundle["included_associations"][1]["source"]["source_locator"] = "b2://salem-data/archive/placement-tests/other/source.json"
    with pytest.raises(MembershipError, match="same destination"):
        build_plan(rehash(bundle), "fixture", volume(), [])
    bundle["included_associations"][1]["container_relative_path"] = "other/source.json"
    plan = build_plan(rehash(bundle), "fixture", volume(), [])
    assert plan["counts"]["objects"] == 2


def test_shared_physical_object_requires_one_path():
    bundle = fixture_bundle()
    bundle["included_associations"][1]["container_relative_path"] = "other/source.json"
    with pytest.raises(MembershipError, match="conflicting destination"):
        build_plan(rehash(bundle), "fixture", volume(), [])


def test_manifest_digest_is_checked_before_planning():
    bundle = fixture_bundle()
    bundle["membership_revision"] = 3
    with pytest.raises(MembershipError, match="digest differs"):
        build_plan(bundle, "fixture", volume(), [])


def publication_fixture():
    """Construct complete synthetic version references for catalog validation only."""
    plan = build_plan(fixture_bundle(), "fixture", volume(), []) | {"plan_id": "fixture-plan"}
    prefix = plan["home"] + ".propria/placements/fixture-plan/"
    receipt = {key: plan[key] for key in ("plan_id", "plan_digest", "container_id", "membership_revision_id",
               "membership_revision", "manifest_digest", "volume", "home", "exclusions", "exclusions_ref")}
    receipt.update(source_retained=True, receipt_key=prefix + "publication.json", receipt_version="publication-version",
        members=[member | {"destination_version": "destination-version", "sha256": "a"*64, "sha1": "b"*40,
                  "verification_receipt_key": prefix + "member/verification.json",
                  "verification_receipt_version": "verification-version", "source_retained": True}
                 for member in plan["members"]])
    return plan, receipt


def test_publication_requires_complete_verification_not_just_matching_plan_id():
    plan, receipt = publication_fixture()
    validate_publication(plan, receipt)
    receipt["members"] = []
    with pytest.raises(MembershipError, match="Every planned member"):
        validate_publication(plan, receipt)


@pytest.mark.parametrize("field,value", [("destination_version", ""), ("destination_version", "null"),
    ("sha256", "bad"), ("verification_receipt_version", ""), ("source_retained", False),
    ("key", "different-source"), ("b2_version", "different-version"), ("size", 7),
    ("verification_receipt_key", "other/receipt")])
def test_publication_rejects_incomplete_or_changed_member_proof(field, value):
    plan, receipt = publication_fixture()
    receipt["members"][0][field] = value
    with pytest.raises(MembershipError, match="Member proof differs"):
        validate_publication(plan, receipt)
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)


def test_a_destination_that_would_rename_the_file_is_refused():
    """Matt 2026-11-16 11:24: "You don't rename the files." Placement copies a file under its own name; only the
    folder above it (the package folder) is named. Claude Code · Opus 5.5 · 2026-11-16 (task studio)."""
    bundle = fixture_bundle()
    for association in bundle["included_associations"]:
        association["container_relative_path"] = "CHATGPT-MS-matt_salemnet-122025/renamed.json"
    with pytest.raises(MembershipError) as refused:
        build_plan(rehash(bundle), "fixture", volume(), [])
    assert refused.value.error["code"] == "file_rename_refused"
    bundle = fixture_bundle()
    for association in bundle["included_associations"]:
        association["container_relative_path"] = "CHATGPT-MS-matt_salemnet-122025/source.json"
    plan = build_plan(rehash(bundle), "fixture", volume(), [])
    assert all(m["destination"].endswith("/CHATGPT-MS-matt_salemnet-122025/source.json") for m in plan["members"])


# -- package-folder layout (Matt 2026-11-23 17:03-17:06; Claude Code · Opus 5.5 · 2026-11-23) ---------------------
def test_package_files_land_in_the_package_folder_under_their_original_names():
    """``<home>/<package name>/<original file>``; the package's metadata folder sits beside it (home.build_home)."""
    plan = build_plan(fixture_bundle(), "SMS-M_SALEM__ctr_d9feba22", volume(), [])
    assert [m["destination"] for m in plan["members"]] == [
        "vault/propria-containers/SMS-M_SALEM__ctr_d9feba22/PKG-ONE/source.json"]
    assert plan["members"][0]["key"].rsplit("/", 1)[-1] == "source.json"


def test_a_package_adopted_before_folders_is_planned_into_its_label_folder():
    """A package with no stored folder (adopted before 2026-11-23, files at the top of the home) gets its label."""
    bundle = fixture_bundle()
    bundle["packages"][0]["definition"] = {"id": "p0", "group_key": "export_chatgpt"}
    for association in bundle["included_associations"]:
        association["container_relative_path"] = "source.json"
    plan = build_plan(rehash(bundle), "ctr_b13dad00", volume(), [])
    assert plan["members"][0]["destination"] == "vault/propria-containers/ctr_b13dad00/export_chatgpt/source.json"


def test_a_detector_label_is_made_safe_and_one_with_nothing_usable_is_refused():
    """The folder is the package's label (never the file's name), made safe (``naming.safe_folder_name``)."""
    bundle = fixture_bundle()
    bundle["packages"][0]["definition"] = {"id": "p0", "group_key": "+1 906.204"}
    for association in bundle["included_associations"]:
        association["container_relative_path"] = "source.json"
    plan = build_plan(rehash(bundle), "fixture", volume(), [])
    assert plan["members"][0]["destination"] == "vault/propria-containers/fixture/1_906_204/source.json"
    bundle["packages"][0]["definition"] = {"id": "p0", "group_key": "+++"}
    with pytest.raises(MembershipError) as refused:
        build_plan(rehash(bundle), "fixture", volume(), [])
    assert refused.value.error["code"] == "invalid_name"


def test_package_scope_plans_only_the_approved_packages():
    bundle = fixture_bundle()
    other = copy.deepcopy(bundle["included_associations"][0]) | {"association_id": "b0", "package_id": "p1",
                                                                   "container_relative_path": "PKG-TWO/two.json"}
    other["source"]["source_locator"] = "b2://salem-data/archive/placement-tests/two.json"
    bundle["included_associations"].append(other)
    bundle["packages"].append({"package_id": "p1", "package_revision": 1,
                               "definition": {"id": "p1", "group_key": "PKG-TWO", "folder": "PKG-TWO"}})
    rehash(bundle)
    assert build_plan(bundle, "fixture", volume(), [])["counts"]["objects"] == 2
    scoped = build_plan(bundle, "fixture", volume(), [], package_ids=["p1"])
    assert [m["destination"] for m in scoped["members"]] == ["vault/propria-containers/fixture/PKG-TWO/two.json"]
    assert scoped["package_ids"] == ["p1"]
    with pytest.raises(MembershipError):
        build_plan(bundle, "fixture", volume(), [], package_ids=["not-here"])


def test_package_folder_is_the_package_name_with_an_id_suffix_only_on_a_clash():
    from propria_containerkit.naming import package_folder_name

    assert package_folder_name("SMS-KK-8102689630-021825", "pkg_0123456789ab", set()) == "SMS-KK-8102689630-021825"
    assert package_folder_name("notes", "pkg_0123456789ab", {"NOTES", "other"}) == "notes__pkg_01234567"
    assert package_folder_name("chat 1", "pkg_0123456789ab", set(),
                               "chatgpt/mattsalem85") == "chatgpt/mattsalem85/chat_1"
    with pytest.raises(MembershipError):
        package_folder_name("...", "pkg_0123456789ab", set())


def test_ai_chat_service_and_account_come_from_the_package():
    from propria_containerkit.naming import chat_service_path

    assert chat_service_path({"kind": "ai_conversation", "identity": {
        "platform": "chatgpt", "account": "mattsalem85@gmail.com"}})["path"] == "chatgpt/mattsalem85"
    unknown = chat_service_path({"kind": "unresolved", "package_format": "claude_official_export"})
    assert unknown == {"path": "claude", "service": "claude", "account": None, "account_known": False}
    assert chat_service_path({"kind": "files", "identity": {"platform": "unknown"}}) is None
    assert chat_service_path({"kind": "files", "package_format": "smsbackuprestore_sms_xml"}) is None
