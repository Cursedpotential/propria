package georaw

import (
	"strings"
	"testing"
)

func validInput() Input {
	return Input{IngestID: 17, ContractVersion: ContractVersion, Mode: ModeIngest, CommandRef: "geo_raw_command:17"}
}

func validBatch() BatchRef {
	return BatchRef{IngestID: 17, BatchID: 3, ArtifactKey: "geo/raw/17/batch-3.json",
		ArtifactVersion: "actual-b2-version", ArtifactSHA256: strings.Repeat("a", 64), RowCount: 4}
}

func TestInputRequiresExplicitAuthorizedReceiptCommand(t *testing.T) {
	good := validInput()
	if err := good.Validate(); err != nil {
		t.Fatal(err)
	}
	cases := map[string]Input{}
	for _, name := range []string{"zero receipt", "wrong contract", "implicit mode", "missing command", "control in command"} {
		cases[name] = good
	}
	value := cases["zero receipt"]; value.IngestID = 0; cases["zero receipt"] = value
	value = cases["wrong contract"]; value.ContractVersion = "other"; cases["wrong contract"] = value
	value = cases["implicit mode"]; value.Mode = ""; cases["implicit mode"] = value
	value = cases["missing command"]; value.CommandRef = ""; cases["missing command"] = value
	value = cases["control in command"]; value.CommandRef = "command\nother"; cases["control in command"] = value
	for name, input := range cases {
		t.Run(name, func(t *testing.T) {
			if input.Validate() == nil {
				t.Fatal("invalid command was accepted")
			}
		})
	}
	if WorkflowID(17) != "geo-raw-17" {
		t.Fatal("numeric receipt identity changed")
	}
}

func TestBatchRequiresExactVersionAndFullDigest(t *testing.T) {
	batch := validBatch()
	if err := batch.validate(17); err != nil {
		t.Fatal(err)
	}
	variants := []BatchRef{batch, batch, batch, batch, batch}
	variants[0].IngestID = 18
	variants[1].ArtifactVersion = ""
	variants[2].ArtifactSHA256 = strings.Repeat("a", 32)
	variants[3].ArtifactSHA256 = strings.Repeat("A", 64)
	variants[4].RowCount = -1
	for _, invalid := range variants {
		if invalid.validate(17) == nil {
			t.Fatalf("invalid artifact was accepted: %+v", invalid)
		}
	}
}

func TestResolvedPendingBatchCannotBeSkippedAsCompletedOrInspection(t *testing.T) {
	input := validInput()
	batch := validBatch()
	result := ResolveResult{IngestID: 17, ContractVersion: ContractVersion, Status: "ready",
		LeaseRef: "opaque-fenced-lease", PendingBatch: &batch, SizeBytes: 100}
	if err := validateResolved(input, result); err != nil {
		t.Fatal(err)
	}
	result.Status = "complete"
	if validateResolved(input, result) == nil {
		t.Fatal("completed receipt accepted a pending unverified batch")
	}
	result.Status = "ready"
	input.Mode = ModeInspect
	if validateResolved(input, result) == nil {
		t.Fatal("inspection accepted a pending raw batch")
	}
}

func TestVerifiedReceiptConservesPendingRowsAndCoverage(t *testing.T) {
	input := validInput()
	batch := validBatch()
	before := Progress{Rows: 5, Batches: 2, ScannedBytes: 20, SizeBytes: 100}
	good := VerifyResult{IngestID: 17, BatchID: 3, Verified: true, Rows: 9, Batches: 3,
		ScannedBytes: 40, SizeBytes: 100}
	if err := validateVerified(input, batch, before, good); err != nil {
		t.Fatal(err)
	}
	bad := []VerifyResult{good, good, good, good, good, good}
	bad[0].Rows = 8
	bad[1].Batches = 2
	bad[2].ScannedBytes = 19
	bad[3].SizeBytes = 101
	bad[4].Verified = false
	bad[5].Done = true
	for _, result := range bad {
		if validateVerified(input, batch, before, result) == nil {
			t.Fatalf("inconsistent readback accepted: %+v", result)
		}
	}
}

func TestUnknownTotalStaysUnknownAndEOFMustMatchKnownTotal(t *testing.T) {
	batch := validBatch()
	before := Progress{Rows: 5, Batches: 2, ScannedBytes: 20, SizeBytes: 100}
	result := VerifyResult{IngestID: 17, BatchID: 3, Verified: true, Rows: 9, Batches: 3,
		ScannedBytes: 40, SizeBytes: 100}
	if err := validateVerified(validInput(), batch, before, result); err != nil || result.RowsTotal != nil {
		t.Fatal("unknown source total was rejected or invented", err)
	}
	total := int64(10)
	before.RowsTotal, result.RowsTotal = &total, &total
	batch.Done, result.Done = true, true
	if validateVerified(validInput(), batch, before, result) == nil {
		t.Fatal("EOF accepted fewer rows than the independently known total")
	}
}

func TestProgressSnapshotDoesNotAliasTotal(t *testing.T) {
	total := int64(1234)
	progress := Progress{IngestID: 17, RowsTotal: &total}
	snapshot := progress.snapshot()
	*snapshot.RowsTotal = 99
	if *progress.RowsTotal != 1234 {
		t.Fatal("query result mutated workflow bookkeeping")
	}
}

func TestEOFRequiresEveryOriginalByteEvenWithoutKnownRowTotal(t *testing.T) {
	batch := validBatch()
	batch.Done = true
	before := Progress{Rows: 5, Batches: 2, ScannedBytes: 20, SizeBytes: 100}
	result := VerifyResult{IngestID: 17, BatchID: 3, Verified: true, Done: true,
		Rows: 9, Batches: 3, ScannedBytes: 99, SizeBytes: 100}
	if validateVerified(validInput(), batch, before, result) == nil {
		t.Fatal("EOF accepted incomplete original byte coverage")
	}
	result.ScannedBytes = 100
	if err := validateVerified(validInput(), batch, before, result); err != nil {
		t.Fatal(err)
	}
}

func TestTrustedActivityQueueUsesDefaultOrConfiguredQueue(t *testing.T) {
	input := validInput()
	if input.activityQueue() != ActivityTaskQueue {
		t.Fatal("omitted activity queue changed the production default")
	}
	input.ActivityTaskQueue = "geo-raw-private-python-17"
	if err := input.Validate(); err != nil {
		t.Fatal(err)
	}
	for _, long := range []bool{false, true} {
		if activityOptions(input.activityQueue(), long).TaskQueue != input.ActivityTaskQueue {
			t.Fatal("configured queue was not propagated to Activity options")
		}
	}
	for _, invalid := range []string{" queue", "queue ", "queue\nother", "queue\x00other", strings.Repeat("q", 2049)} {
		input.ActivityTaskQueue = invalid
		if input.Validate() == nil {
			t.Fatal("invalid trusted queue configuration was accepted")
		}
	}
}
