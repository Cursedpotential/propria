// Package sourceidentity authenticates immutable upload acquisition facts without treating byte equality as source identity.
// Inputs: server acquisition ID, sealed digest/length and mounted key; outputs: opaque authenticated receipt.
// Effects: none; choose before catalog registration, separately from provider byte verification.
package sourceidentity

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"github.com/google/uuid"
	"strings"
)

// Receipt binds a server-minted acquisition to the exact immutable landing bytes.
// Inputs: upload facts; outputs: signed claims. Effects: none; choose per upload, including equal-byte acquisitions.
type Receipt struct {
	AcquisitionID  string `json:"acquisition_id"`
	AcquisitionRef string `json:"acquisition_ref"`
	SHA256         string `json:"sha256"`
	ByteLength     int64  `json:"byte_length"`
}

// Sign authenticates one bounded acquisition receipt using a domain-separated HMAC.
// Inputs: mounted key and canonical claims; outputs: opaque validation reference. Effects: none.
// Choose for server ingress only; this proof authenticates identity and does not replace placement readback.
func Sign(key []byte, r Receipt) (string, error) {
	if len(key) < 32 || !valid(r) {
		return "", errors.New("invalid acquisition receipt configuration or claims")
	}
	raw, err := json.Marshal(r)
	if err != nil {
		return "", err
	}
	m := hmac.New(sha256.New, key)
	_, _ = m.Write([]byte("probata-upload-acquisition-v1\x00"))
	_, _ = m.Write(raw)
	return "upload-acquisition-v1." + base64.RawURLEncoding.EncodeToString(raw) + "." + base64.RawURLEncoding.EncodeToString(m.Sum(nil)), nil
}

// Verify checks an opaque receipt against all expected acquisition facts without revealing signing material.
// Inputs: mounted key, token and expected facts; outputs: admission error. Effects: none.
// Choose for every newly associated member; callers must also verify the source provider bytes independently.
func Verify(key []byte, token string, expected Receipt) error {
	if len(token) > 2048 || !valid(expected) {
		return errors.New("invalid acquisition receipt")
	}
	want, err := Sign(key, expected)
	if err != nil || !hmac.Equal([]byte(want), []byte(token)) {
		return errors.New("acquisition receipt does not authenticate these exact upload facts")
	}
	return nil
}

// valid checks canonical receipt coordinates; inputs: claims; outputs: validity; effects: none.
func valid(r Receipt) bool {
	id, err := uuid.Parse(r.AcquisitionID)
	if err != nil || id.String() != r.AcquisitionID {
		return false
	}
	b, err := hex.DecodeString(r.SHA256)
	return err == nil && len(b) == sha256.Size && strings.ToLower(r.SHA256) == r.SHA256 && r.ByteLength >= 0 && r.AcquisitionRef == "upload://"+r.SHA256
}
