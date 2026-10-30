package runtimeapi

import (
	"bytes"
	"context"
	"net/http"
	"testing"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/sourceidentity"
	"github.com/stretchr/testify/require"
)

// TestPlacementAuthenticatesEachAddedMember proves a root receipt cannot authorize arbitrary companion bytes.
func TestPlacementAuthenticatesEachAddedMember(t *testing.T) {
	key := bytes.Repeat([]byte("k"), 32)
	digest := "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
	p := placement.IdentityProvenance{Kind: "new-upload", AcquisitionID: "11111111-1111-4111-8111-111111111111", AcquisitionRef: "upload://" + digest}
	var err error
	p.ValidationRef, err = sourceidentity.Sign(key, sourceidentity.Receipt{AcquisitionID: p.AcquisitionID, AcquisitionRef: p.AcquisitionRef, SHA256: digest, ByteLength: 7})
	require.NoError(t, err)
	m := placement.Member{MemberID: "member", NativePath: "native/source.txt", Required: true, SHA256: digest, Bytes: 7, Source: placement.Location{Provider: "upload", Key: digest, VersionID: digest}, AcquisitionProvenance: &p}
	h := &SourcePlacementHTTPHandler{key: key}
	require.NoError(t, h.verifyMembers([]placement.Member{m}, nil))
	changed := m
	changed.Bytes++
	require.Error(t, h.verifyMembers([]placement.Member{changed}, nil))
	companion := m
	companion.MemberID = "companion"
	companion.SHA256 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
	require.Error(t, h.verifyMembers([]placement.Member{m, companion}, nil))
	require.NoError(t, h.verifyMembers([]placement.Member{{MemberID: "missing", NativePath: "native/required.json", Required: true}}, nil))
	require.True(t, rootAcquisitionMember(p, []placement.Member{m}))
	require.False(t, rootAcquisitionMember(placement.IdentityProvenance{AcquisitionID: "other"}, []placement.Member{m}))
	require.False(t, rootAcquisitionMember(p, []placement.Member{{MemberID: "forged-root", AcquisitionProvenance: &p}}), "missing slot must not confer root acquisition identity")
}

// TestPlacementUnavailableIsExplicitWithoutCaseScope keeps unconfigured dependencies visible without dispatch or invented scope.
func TestPlacementUnavailableIsExplicitWithoutCaseScope(t *testing.T) {
	h, err := NewSourcePlacementHTTPHandler(nil, serviceTokenPath(t), bytes.Repeat([]byte("k"), 32), nil)
	require.NoError(t, err)
	w := servePreview(h.Routes(), http.MethodGet, "/reference-import/placement/operations/selected-operation", nil)
	require.Equal(t, 503, w.Code, w.Body.String())
	require.Contains(t, w.Body.String(), "placement_unavailable")
	require.NotContains(t, w.Body.String(), "matter_id")
}

// TestProcessingPlacementGateHasZeroDispatchOnIncompleteProof enforces backend admission independently of Sources controls.
// Placement is optional for ordinary processing (context-first ingestion), so an absent proof starts normally;
// a proof that is supplied but incomplete must be refused with zero workflow dispatch.
// Inputs: start bodies with an empty proof object and with a proof naming a non-B2 source. Outputs: 409 and no Start call.
func TestProcessingPlacementGateHasZeroDispatchOnIncompleteProof(t *testing.T) {
	for name, body := range map[string]string{
		"empty proof":         `{"request_id":"unplaced","matter_id":"01a0f751-e07b-75cc-9ad5-63ad9449a8ba","court_case_id":"01a0f751-e07b-76a1-a738-eb3e3aa3e68c","source_ref":"upload://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","declared_format":"sms_xml","parser_options_ref":"options-1","placement_proof":{}}`,
		"proof on upload ref": `{"request_id":"unplaced","matter_id":"01a0f751-e07b-75cc-9ad5-63ad9449a8ba","court_case_id":"01a0f751-e07b-76a1-a738-eb3e3aa3e68c","source_ref":"upload://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","declared_format":"sms_xml","parser_options_ref":"options-1","placement_proof":{"unit_id":"u","content_version":"v1","member_revision":1,"receipt_id":"r","member_ids":["m"]}}`,
	} {
		t.Run(name, func(t *testing.T) {
			h, _, workflow := previewTestHandler(t)
			w := servePreview(h.Routes(), http.MethodPost, "/reference-import/start", []byte(body))
			require.Equal(t, 409, w.Code, w.Body.String())
			require.Empty(t, workflow.started.RequestID)
			require.Contains(t, w.Body.String(), "blocker")
		})
	}
}

// TestProcessingPlacementGateRechecksDependency proves an outage never erases final-home proof or starts processing.
func TestProcessingPlacementGateRechecksDependency(t *testing.T) {
	h, _, workflow := previewTestHandler(t)
	admitPreviewFixture(t, h)
	h.UseSourcePlacement(unavailablePlacementAdmission{})
	body := []byte(`{"request_id":"blocked","matter_id":"01a0f751-e07b-75cc-9ad5-63ad9449a8ba","court_case_id":"01a0f751-e07b-76a1-a738-eb3e3aa3e68c","source_ref":"b2://fixture/SourceCorpus/documents/unit/source.xml?versionId=fixture-version","declared_format":"sms_xml","parser_options_ref":"options-1","placement_proof":{"unit_id":"fixture-unit","content_version":"v1","member_revision":1,"receipt_id":"fixture-receipt","member_ids":["fixture-member"]}}`)
	w := servePreview(h.Routes(), http.MethodPost, "/reference-import/start", body)
	require.Equal(t, 503, w.Code, w.Body.String())
	require.Empty(t, workflow.started.RequestID)
}

type unavailablePlacementAdmission struct{}

// Admit simulates a dependency outage rather than falsely reporting absence; inputs: proof; outputs: unavailable; effects: none.
func (unavailablePlacementAdmission) Admit(context.Context, placement.AdmissionRequest) (placement.Admission, error) {
	return placement.Admission{}, placement.ErrUnavailable
}
