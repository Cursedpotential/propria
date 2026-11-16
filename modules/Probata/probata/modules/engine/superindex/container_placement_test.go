package superindex

import (
	"encoding/json"
	"strings"
	"testing"
)

func placementTestRequest() ContainerPlacementRequest {
	return ContainerPlacementRequest{PlanID: "placement_fixture", PlanDigest: strings.Repeat("a", 64)}
}

func TestContainerPlacementRequestAndContinuation(t *testing.T) {
	base := placementTestRequest()
	// The steps run on the Go worker (pymove): no queue, and the retired "superindex" value is accepted and dropped.
	got, err := base.normalized(false)
	if err != nil || got.ActivityTaskQueue != "" {
		t.Fatalf("no queue: got=%+v error=%v", got, err)
	}
	legacy := base
	legacy.ActivityTaskQueue = TaskQueue
	if got, err := legacy.normalized(false); err != nil || got.ActivityTaskQueue != "" {
		t.Fatalf("retired queue value: got=%+v error=%v", got, err)
	}
	cases := []struct {
		name   string
		change func(*ContainerPlacementRequest)
	}{
		{"empty plan", func(v *ContainerPlacementRequest) { v.PlanID = "" }},
		{"path plan", func(v *ContainerPlacementRequest) { v.PlanID = "../other" }},
		{"control plan", func(v *ContainerPlacementRequest) { v.PlanID = "bad\nplan" }},
		{"oversized plan", func(v *ContainerPlacementRequest) { v.PlanID = strings.Repeat("x", 129) }},
		{"short digest", func(v *ContainerPlacementRequest) { v.PlanDigest = "abc" }},
		{"non hex digest", func(v *ContainerPlacementRequest) { v.PlanDigest = strings.Repeat("z", 64) }},
		{"non canonical digest", func(v *ContainerPlacementRequest) { v.PlanDigest = strings.Repeat("A", 64) }},
		{"wrong queue", func(v *ContainerPlacementRequest) { v.ActivityTaskQueue = "proffer-desktop-v1" }},
		{"negative cursor", func(v *ContainerPlacementRequest) { v.NextMember = -1 }},
		{"negative count", func(v *ContainerPlacementRequest) { v.ExpectedMemberCount = -1 }},
		{"external cursor", func(v *ContainerPlacementRequest) { v.NextMember, v.ExpectedMemberCount = 1, 2 }},
		{"external count", func(v *ContainerPlacementRequest) { v.ExpectedMemberCount = 2 }},
	}
	for _, item := range cases {
		t.Run(item.name, func(t *testing.T) {
			in := base
			item.change(&in)
			if _, err := in.normalized(false); err == nil {
				t.Fatal("invalid initial request accepted")
			}
		})
	}
	continued := base
	continued.NextMember, continued.ExpectedMemberCount = 100, 101
	if _, err := continued.normalized(true); err != nil {
		t.Fatalf("valid continuation rejected: %v", err)
	}
	continued.NextMember = 102
	if _, err := continued.normalized(true); err == nil {
		t.Fatal("cursor beyond frozen count accepted")
	}
	if _, err := base.normalized(true); err == nil {
		t.Fatal("continuation without saved count/cursor accepted")
	}
}

func TestContainerPlacementZeroMemberIndexSurvivesJSON(t *testing.T) {
	zero := int64(0)
	in := ContainerPlacementActivityInput{PlanID: "placement_fixture", PlanDigest: strings.Repeat("a", 64), MemberIndex: &zero}
	encoded, err := json.Marshal(in)
	if err != nil || !strings.Contains(string(encoded), `"member_index":0`) {
		t.Fatalf("first member disappeared from Activity input: %s, %v", encoded, err)
	}
	in.MemberIndex = nil
	encoded, err = json.Marshal(in)
	if err != nil || strings.Contains(string(encoded), "member_index") {
		t.Fatalf("nonmember Activity unexpectedly has a member index: %s, %v", encoded, err)
	}
}

func TestContainerPlacementPreparePinsCountAcrossRuns(t *testing.T) {
	in := placementTestRequest()
	valid := placementPrepared{PlanID: in.PlanID, PlanDigest: in.PlanDigest, MemberCount: 200}
	if err := in.checkPrepared(valid); err != nil {
		t.Fatal(err)
	}
	in.ExpectedMemberCount = 199
	if err := in.checkPrepared(valid); err == nil {
		t.Fatal("changed frozen member count accepted")
	}
	in.ExpectedMemberCount = 0
	valid.MemberCount = 0
	if err := in.checkPrepared(valid); err == nil {
		t.Fatal("empty plan accepted")
	}
	valid.MemberCount, valid.PlanID = 200, "other_plan"
	if err := in.checkPrepared(valid); err == nil {
		t.Fatal("wrong plan accepted")
	}
}

func TestContainerPlacementMemberReceiptCannotSkipVerification(t *testing.T) {
	in := placementTestRequest()
	zero := int64(0)
	valid := placementMemberReceipt{PlanID: in.PlanID, PlanDigest: in.PlanDigest, MemberIndex: &zero,
		State: "copied_unverified", ReceiptKey: "fixture/copy.json", ReceiptVersion: "provider-version"}
	if err := in.checkMember(valid, 0, "copied_unverified"); err != nil {
		t.Fatal(err)
	}
	if err := in.checkMember(valid, 0, "verified"); err == nil {
		t.Fatal("copy-only receipt passed verification")
	}
	valid.State = "verified"
	if err := in.checkMember(valid, 1, "verified"); err == nil {
		t.Fatal("wrong member accepted")
	}
	valid.MemberIndex = nil
	if err := in.checkMember(valid, 0, "verified"); err == nil {
		t.Fatal("missing member index silently became zero")
	}
	valid.MemberIndex, valid.ReceiptVersion = &zero, ""
	if err := in.checkMember(valid, 0, "verified"); err == nil {
		t.Fatal("unpinned receipt accepted")
	}
}

func TestContainerPlacementPublicationRequiresRetainedSourceAndProof(t *testing.T) {
	in := placementTestRequest()
	valid := ContainerPlacementReceipt{PlanID: in.PlanID, PlanDigest: in.PlanDigest,
		State: "published", PublicationReceiptID: "publication_fixture", ReceiptKey: "fixture/publication.json",
		ReceiptVersion: "provider-version", SourceRetained: true}
	if err := in.checkPublication(valid); err != nil {
		t.Fatal(err)
	}
	cases := []func(*ContainerPlacementReceipt){
		func(v *ContainerPlacementReceipt) { v.SourceRetained = false },
		func(v *ContainerPlacementReceipt) { v.PlanDigest = strings.Repeat("b", 64) },
		func(v *ContainerPlacementReceipt) { v.State = "verified" },
		func(v *ContainerPlacementReceipt) { v.PublicationReceiptID = "" },
		func(v *ContainerPlacementReceipt) { v.ReceiptKey = "" },
		func(v *ContainerPlacementReceipt) { v.ReceiptVersion = "" },
	}
	for index, change := range cases {
		receipt := valid
		change(&receipt)
		if err := in.checkPublication(receipt); err == nil {
			t.Fatalf("incomplete publication case %d accepted", index)
		}
	}
}
