// Byline: Codex · GPT-6.1 · 2026-10-04.
package librarysync

import (
	"errors"
	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"os"
	"strings"

	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
)

const (
	EnvBackendURL   = "TOOLKIT_LIBRARY_SYNC_BACKEND_URL"
	EnvTokenFile    = "TOOLKIT_LIBRARY_SYNC_TOKEN_FILE"
	EnvAccountScope = "TOOLKIT_LIBRARY_SYNC_ACCOUNT_SCOPE"
	EnvLegalRoot    = "TOOLKIT_LIBRARY_SYNC_LEGAL_ROOT"
)

// NewServiceFromEnv composes sync using primary storage and existing validator artifact/extractor dependencies.
// Inputs: parent-owned artifacts, pinned extractor, server signing key, explicit *_FILE/origin/scope configuration.
// Outputs: ready service or visible configuration error. Effects: bounded mounted-file reads only; no DB, deploy or new runtime.
// Choose at existing worker composition; register workflow/Activities separately. Approval/currency reviewer keys are never required.
func NewServiceFromEnv(artifacts libraryvalidation.Artifacts, extractor libraryvalidation.Extractor, signingKey []byte) (*Service, error) {
	a, ok := artifacts.(libraryvalidation.VersionedArtifacts)
	if !ok || a.Validate() != nil {
		return nil, errors.New("library sync requires the registered primary store")
	}
	deps, err := NewOriginalReaderFromEnv(a.Store)
	if err != nil {
		return nil, err
	}
	return NewService(deps.Scope, deps.Storage, deps.Backend, artifacts, extractor, signingKey)
}

// NewOriginalReaderFromEnv reuses the caller's registered store without loading a second set of credentials.
func NewOriginalReaderFromEnv(active libraryvalidation.VersionStore) (*PinnedOriginalReader, error) {
	token, err := libraryvalidation.ReadCredentialFile(os.Getenv(EnvTokenFile), "TOOLKIT_LIBRARY_SYNC_TOKEN")
	if err != nil {
		return nil, errors.New(EnvTokenFile + " missing or invalid")
	}
	backend, err := NewHTTPBackend(strings.TrimSpace(os.Getenv(EnvBackendURL)), token, nil)
	if err != nil {
		return nil, err
	}
	_, bucket, err := objectstores.RequirePrimary()
	if err != nil {
		return nil, err
	}
	provider, ok := active.(smsthreads.S3Store)
	if !ok {
		return nil, errors.New("library sync requires native version listing and outbox metadata on the selected store")
	}
	scope := Scope{AccountScope: os.Getenv(EnvAccountScope), Bucket: bucket, LegalRoot: os.Getenv(EnvLegalRoot)}
	store := VersionStorage{Client: provider.Client, Scope: scope}
	err = scope.Validate()
	if err != nil {
		return nil, err
	}
	return NewOriginalReader(scope, &store, backend)
}
