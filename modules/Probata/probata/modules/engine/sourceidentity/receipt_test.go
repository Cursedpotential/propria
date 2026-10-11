package sourceidentity

import (
	"strings"
	"testing"
)

// TestReceiptIdentityAndTamper proves equal bytes do not merge acquisitions and all receipt facts remain authenticated.
func TestReceiptIdentityAndTamper(t *testing.T) {
	key := []byte(strings.Repeat("k", 32))
	a := Receipt{"11111111-1111-4111-8111-111111111111", "upload://" + strings.Repeat("a", 64), strings.Repeat("a", 64), 42}
	token, err := Sign(key, a)
	if err != nil {
		t.Fatal(err)
	}
	if err = Verify(key, token, a); err != nil {
		t.Fatal(err)
	}
	b := a
	b.AcquisitionID = "22222222-2222-4222-8222-222222222222"
	other, _ := Sign(key, b)
	if other == token {
		t.Fatal("equal bytes merged acquisition identity")
	}
	for _, mutate := range []func(*Receipt){func(r *Receipt) { r.AcquisitionID = b.AcquisitionID }, func(r *Receipt) { r.ByteLength++ }, func(r *Receipt) { r.SHA256 = strings.Repeat("b", 64) }, func(r *Receipt) { r.AcquisitionRef = "upload://" + strings.Repeat("b", 64) }} {
		bad := a
		mutate(&bad)
		if Verify(key, token, bad) == nil {
			t.Fatal("changed receipt admitted")
		}
	}
	if Verify([]byte(strings.Repeat("x", 32)), token, a) == nil || Verify(key, token+"x", a) == nil {
		t.Fatal("wrong key or token admitted")
	}
}
