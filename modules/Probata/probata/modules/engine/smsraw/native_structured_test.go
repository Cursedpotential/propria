package smsraw

import (
	"encoding/json"
	"testing"
)

func structuredFixture(t *testing.T, format string, ordinal int, source, fields map[string]any) json.RawMessage {
	t.Helper()
	makeJSON := func(value any) string {
		b, err := json.Marshal(value)
		if err != nil {
			t.Fatal(err)
		}
		return string(b)
	}
	meta := map[string]any{"duckdb_template": format, "record_ordinal": ordinal, "source_row": source,
		"stored_bytes_representation": "duckdb_canonical_source_row_json", "source_byte_offsets_available": false}
	return json.RawMessage(makeJSON(map[string]string{"stored_bytes": makeJSON(source), "native_fields": makeJSON(fields), "native_metadata": makeJSON(meta)}))
}

func TestStructuredNativeFiMetadataAndOriginalPin(t *testing.T) {
	n := NativeInput{Format: formatGoogleFiHistory, SHA256: "verified-sha"}
	r := ProcessRequest{SourceID: "source-id", VersionID: "immutable-version"}
	fields := map[string]any{"record_kind": "object", "event_type": "text_event", "direction": "inbound",
		"raw_timestamp": "May 17, 2026 12:16 PM", "occurred_at": "2026-05-17T16:16:00Z", "time_precision": "minute",
		"usage_type": "Received text", "message_body_available": false, "remote_phone_as_recorded": "Unknown"}
	source := map[string]any{"Date (-04:00)": "May 17, 2026", "Time (-04:00)": "12:16 PM", "Phone #": "Unknown", "Type": "Received text"}
	row, err := structuredNativeRow(n, r, "seafile:library/key", "template-sha", 1, structuredFixture(t, n.Format, 1, source, fields))
	if err != nil {
		t.Fatal(err)
	}
	if row["source_sha256"] != n.SHA256 || row["template_sha256"] != "template-sha" || row["source_b2_version_id"] != r.VersionID ||
		row["message_body_available"] != false || row["source_byte_offsets_available"] != false || row["record_id"] != "verified-sha_1" {
		t.Fatalf("wrong source provenance: %v", row)
	}
	for _, key := range []string{"record_hash", "body", "thread_key", "owner_phone_as_recorded"} {
		if _, exists := row[key]; exists {
			t.Fatalf("invented field: %s", key)
		}
	}
	if _, present := row["derived_row_sha256"]; !present {
		t.Fatal("missing labeled canonical row digest")
	}
	if _, err := structuredNativeRow(n, r, "source", "template", 2, structuredFixture(t, n.Format, 1, source, fields)); err == nil {
		t.Fatal("accepted another source ordinal")
	}
	fields["body"] = "not actually in source"
	if _, err := structuredNativeRow(n, r, "source", "template", 1, structuredFixture(t, n.Format, 1, source, fields)); err == nil {
		t.Fatal("accepted invented carrier message body")
	}
}

func TestStructuredNativePhotosKeepsCommentAndIdentityUnresolved(t *testing.T) {
	n := NativeInput{Format: formatGooglePhotos, SHA256: "pin"}
	fields := map[string]any{"record_kind": "message", "event_type": "comment", "direction": "unknown", "body": "Exact source text",
		"content_url": "https://example.invalid/photo", "content_owner_name": "Owner name", "raw_timestamp": "1735689600",
		"occurred_at": "2025-01-01T00:00:00Z", "identity_resolution": "unresolved_missing_author_and_recipients"}
	source := map[string]any{"text": "Exact source text", "contentOwnerName": "Owner name", "contentUrl": "https://example.invalid/photo"}
	row, err := structuredNativeRow(n, ProcessRequest{VersionID: "pin"}, "source", "template", 1, structuredFixture(t, n.Format, 1, source, fields))
	if err != nil {
		t.Fatal(err)
	}
	if row["body"] != "Exact source text" || row["content_owner_name"] != "Owner name" || row["source_position"] != "sharedAlbumComments[0]" || row["time_status"] != "source_epoch" {
		t.Fatalf("wrong Photos metadata: %v", row)
	}
	for _, k := range []string{"sender", "recipient", "thread_key", "record_hash"} {
		if _, exists := row[k]; exists {
			t.Fatalf("invented field: %s", k)
		}
	}
	fields["direction"] = "inbound"
	if _, err := structuredNativeRow(n, ProcessRequest{}, "source", "template", 1, structuredFixture(t, n.Format, 1, source, fields)); err == nil {
		t.Fatal("inferred Photos direction")
	}
}

func TestNativeArchiveApprovalAndRunLineage(t *testing.T) {
	archive := &VaultArchiveLineage{MemberOperation: "member", Member: "Takeout/Google Fi/records.txt", CRC32: "12345678",
		Original: RetainedArchiveOriginal{Operation: "original", Path: "/Cell/Package/Original.zip",
			Commit: "outer-commit", Size: 17, SHA256: "outer-sha",
			ProviderSource: RetainedArchiveProvider{StorageScheme: "gdrive", Bucket: "fixture", Key: "original.zip",
				Version: "file:revision", MD5: "provider-md5", Size: 17, RetainSource: true}}}
	pin := &VaultPin{Member: "member", Digest: "derived-sha", Manifest: "manifest-sha", Commit: "derived-commit",
		Size: 5, Archive: archive, Package: "package", Cell: "cell", Holder: "matt"}
	r := ProcessRequest{SourceStore: &SourceStore{Scheme: "seafile", Pin: pin}, BackupHolder: "matt",
		VersionID: pin.Commit, SourceSize: pin.Size,
		Native: &NativeInput{Format: formatGoogleFiTakeout, SHA256: pin.Digest, ArchiveMemberOperation: pin.Member}}
	if !approvedArchiveNative(r) {
		t.Fatal("explicit verified archive source refused")
	}
	native := *r.Native
	r.Native = nil
	if approvedArchiveNative(r) {
		t.Fatal("generic auto publication accepted a derivative")
	}
	r.Native = &native
	r.Native.ArchiveMemberOperation = "forged"
	if approvedArchiveNative(r) {
		t.Fatal("forged derivative operation accepted")
	}
	r.Native.ArchiveMemberOperation = pin.Member
	r.BackupHolder = "katrina"
	if approvedArchiveNative(r) {
		t.Fatal("unapproved holder accepted")
	}
	r.BackupHolder = "matt"
	r.Native.Format = "imessage_html"
	if approvedArchiveNative(r) {
		t.Fatal("thread format accepted derivative")
	}
	r.Native.Format = formatGoogleFiTakeout
	r.VersionID = "other"
	if approvedArchiveNative(r) {
		t.Fatal("different version accepted")
	}
	r.VersionID = pin.Commit
	saved := *pin
	saved.Revision++
	if !nativeArchiveRunMatches(&saved, pin) {
		t.Fatal("identical lineage was rejected after revalidation")
	}
	saved.Manifest = "another-manifest"
	if nativeArchiveRunMatches(&saved, pin) {
		t.Fatal("different manifest accepted as existing run")
	}
	saved = *pin
	savedArchive := *pin.Archive
	saved.Archive = &savedArchive
	saved.Archive.Original.ProviderSource.Version = "other:revision"
	if nativeArchiveRunMatches(&saved, pin) {
		t.Fatal("different retained provider revision accepted")
	}
	source := map[string]any{"date": "synthetic", "other": "value"}
	fields := map[string]any{"record_kind": "object", "event_type": "call", "direction": "outbound",
		"raw_timestamp": "2023-10-27 00:00:00", "occurred_at": "2023-10-27T00:00:00Z", "usage_type": "Voice",
		"message_body_available": false, "remote_phone_as_recorded": "Unknown"}
	row, err := structuredNativeRow(*r.Native, r, "source", "template", 1, structuredFixture(t, r.Native.Format, 1, source, fields))
	if err != nil {
		t.Fatal(err)
	}
	if row["archive_member"] != archive.Member || row["archive_lineage"] != archive || row["source_manifest_sha256"] != pin.Manifest {
		t.Fatal("native row lost exact archive provenance")
	}
}
