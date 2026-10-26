package collectionreview

import (
	"encoding/json"
	"net/url"
	"regexp"
)

const NativeSemanticaProfile = "retained-native-semantica/v1"

// ResultSectionReference identifies a section of the same immutable external result.
// Inputs/outputs: fixed reference/pointer metadata. Effects: none; never embeds support text.
type ResultSectionReference struct {
	ResultRef string `json:"result_ref"`
	Pointer   string `json:"pointer"`
}

// NativeResultMetadata records bounded producer identity and native external sections.
// Inputs: exact worker-inspected bytes. Outputs: registration metadata. Effects: none; no generic JSON or bodies.
type NativeResultMetadata struct {
	Request      ResultSectionReference `json:"request"`
	Support      ResultSectionReference `json:"support"`
	Coverage     ResultSectionReference `json:"coverage"`
	ConfigSHA256 string                 `json:"config_sha256"`
	Python       string                 `json:"python"`
	Pydantic     string                 `json:"pydantic"`
}

var nativeRuntimeVersion = regexp.MustCompile(`^[0-9][0-9A-Za-z.+-]{0,79}$`)

// ValidateRegisteredResult dispatches native registration without widening the legacy graph validator.
// Inputs: typed metadata. Outputs: error. Effects: none; authority and actual bytes require private worker checks.
// Choose only for registry persistence/readback; ValidateResult retains its native refusal for graph consumers.
func ValidateRegisteredResult(r ResultBinding) error {
	if r.Native == nil {
		if r.Profile == NativeSemanticaProfile {
			return ErrNativeResultUnavailable
		}
		return ValidateResult(r)
	}
	n := r.Native
	if r.Profile != NativeSemanticaProfile || r.Extractor != "semantica" || !validID(r.CollectionID) || r.CollectionRevision < 1 || r.Bytes < 1 || r.Bytes > 32<<20 || !memberSHA.MatchString(r.SHA256) || r.ResultVersion != r.SHA256 || !memberSHA.MatchString(r.ToolRevision) || !memberSHA.MatchString(n.ConfigSHA256) || r.Generation != "" || r.SupportRef != "" || len(r.Members) == 0 || !nativeRuntimeVersion.MatchString(n.Python) || !nativeRuntimeVersion.MatchString(n.Pydantic) {
		return ErrInvalid
	}
	for _, s := range []string{r.ResultRef, r.ExtractorVersion, r.RequestID} {
		if !bounded(s, 2048) {
			return ErrInvalid
		}
	}
	if !bounded(r.RequestID, 200) {
		return ErrInvalid
	}
	u, e := url.Parse(r.ResultRef)
	if e != nil || u.Scheme != "file" || u.Host != "" || u.RawQuery != "" || u.Fragment != "" || len(u.Path) < 2 || u.Path[0] != '/' {
		return ErrInvalid
	}
	for _, pair := range []struct {
		ref     ResultSectionReference
		pointer string
	}{{n.Request, "/request"}, {n.Support, "/support"}, {n.Coverage, "/coverage"}} {
		if pair.ref.ResultRef != r.ResultRef || pair.ref.Pointer != pair.pointer {
			return ErrInvalid
		}
	}
	for _, m := range r.Members {
		if m.Kind != MemberNativeAI || m.Native == nil {
			return ErrInvalid
		}
	}
	if e = ValidateMembers(r.Members); e != nil {
		return e
	}
	raw, e := json.Marshal(r)
	if e != nil || len(raw) > 1<<20 {
		return ErrInvalid
	}
	return nil
}
