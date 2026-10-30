package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/sourceidentity"
)

const fixtureRoot = "/var/tmp/propria-pivot-20261028/coexistence"

// seed creates two immutable synthetic originals and real signed acquisition DTOs without any catalog write.
// Inputs: explicit fixture upload root and private fixture HMAC key. Outputs: retained registration JSON.
// Effects: exclusive-create local files only; a replay must use the retained JSON instead of overwriting it.
func seed() error {
	if os.Getenv("SOURCE_OBJECT_DIR") != fixtureRoot+"/uploads" {
		return errors.New("fixture root required")
	}
	key, err := os.ReadFile(privateRoot + "fixture-acquisition-key")
	if err != nil || len(key) != 32 {
		return errors.New("fixture key required")
	}
	inputs := []struct{ name, id, text string }{
		{"conversation.json", "42eb7b06-26b5-4d79-8c66-a967df4a6891", `{"fixture":true,"conversation":{"id":"synthetic-conversation","branches":[{"id":"root","parent":null,"role":"user","text":"Draft a synthetic note."},{"id":"draft-a","parent":"root","role":"assistant","created_work":"draft.md"},{"id":"draft-b","parent":"root","role":"assistant","text":"Alternative synthetic branch."}],"tools":[],"attachments":[]}}`},
		{"draft.md", "42eb7b06-26b5-4d79-8c66-a967df4a6892", "# Synthetic working draft\n\nFixture material only. This is not legal advice or evidence.\n"},
	}
	unit := placement.Unit{UnitID: "pivot-fixture-689b-source-v1", UnitSlug: "pivot-fixture-689b-source-v1", ContentVersion: "fixture-package-v1", MemberRevision: 1, Revision: 1, Boundary: "atomic-package", PackageFormat: "synthetic-ai-package", Category: "exports", DecisionRef: "synthetic-coexistence-20261028-689b"}
	for i, input := range inputs {
		data := []byte(input.text)
		hash := sha256.Sum256(data)
		digest := hex.EncodeToString(hash[:])
		proof, err := sourceidentity.Sign(key, sourceidentity.Receipt{AcquisitionID: input.id, AcquisitionRef: "upload://" + digest, SHA256: digest, ByteLength: int64(len(data))})
		if err != nil {
			return err
		}
		provenance := placement.IdentityProvenance{Kind: "new-upload", AcquisitionID: input.id, AcquisitionRef: "upload://" + digest, ValidationRef: proof}
		if i == 0 {
			unit.IdentityRef = "acquisition:" + input.id
			unit.IdentityProvenance = provenance
		}
		member := placement.Member{MemberID: input.name, NativePath: input.name, Required: true, SHA256: digest, Bytes: int64(len(data)), Source: placement.Location{Provider: "upload", Key: digest, VersionID: digest}, AcquisitionProvenance: &provenance}
		unit.Members = append(unit.Members, member)
		if err := createRetained(filepath.Join(fixtureRoot, "uploads", "objects", "sha256", digest[:2], digest+".source"), data); err != nil {
			return err
		}
	}
	data, err := json.MarshalIndent(unit, "", "  ")
	if err != nil {
		return err
	}
	return createRetained(fixtureRoot+"/registration.json", data)
}

// createRetained refuses overwrites and leaves every partial artifact for inspection.
// Inputs: fixture path and synthetic bytes. Outputs: file or error. Effects: exclusive creation, never deletion.
func createRetained(path string, data []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0700); err != nil {
		return err
	}
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return err
	}
	defer f.Close()
	if _, err = f.Write(data); err != nil {
		return err
	}
	return f.Sync()
}
