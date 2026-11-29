// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package profferworker

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/Cursedpotential/probata/engine/holdingsops"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"github.com/jackc/pgx/v5/pgxpool"
)

const holdingsPublicationDescriptorEnv = "HOLDINGS_PUBLICATION_CONFIG_FILE"
const holdingsPublicationDescriptorLimit = 128 * 1024

type holdingsPublicationAuthority struct {
	OwnerSubject string             `json:"owner_subject"`
	Producer     string             `json:"producer"`
	Roots        []holdingsops.Root `json:"roots"`
}

// holdingsPublicationDescriptor belongs to trusted worker bootstrap. No owner,
// root, origin or credential is selected by a Temporal input or producer request.
type holdingsPublicationDescriptor struct {
	ExpectedDatabaseRole    string                         `json:"expected_database_role"`
	Authorities             []holdingsPublicationAuthority `json:"authorities"`
	PublisherOrigin         string                         `json:"publisher_origin"`
	PublisherCredentialFile string                         `json:"publisher_credential_file"`
}

// registerHoldingsPublication reuses the existing worker and operational pool.
// Inputs: fixed descriptor plus existing runtime dependencies. Effects when
// configured: bounded local reads, one existing-pool role check and registration;
// no provider/ELT call, new connection pool, workflow start or schema change.
func registerHoldingsPublication(ctx context.Context, worker holdingsops.PublicationRegistrar, pool *pgxpool.Pool) error {
	filename := strings.TrimSpace(os.Getenv(holdingsPublicationDescriptorEnv))
	if filename == "" {
		return nil
	}
	invalid := func() error { return errors.New("holdings publication bootstrap is unavailable or invalid") }
	if worker == nil || pool == nil {
		return invalid()
	}
	var descriptor holdingsPublicationDescriptor
	if readHoldingsPublicationDescriptor(filename, &descriptor) != nil {
		return invalid()
	}
	if descriptor.ExpectedDatabaseRole == "" || len(descriptor.ExpectedDatabaseRole) > 63 ||
		strings.TrimSpace(descriptor.ExpectedDatabaseRole) != descriptor.ExpectedDatabaseRole {
		return invalid()
	}
	if len(descriptor.Authorities) == 0 || len(descriptor.Authorities) > 256 {
		return invalid()
	}
	origin, err := url.Parse(descriptor.PublisherOrigin)
	if err != nil || origin.Scheme != "https" {
		return invalid()
	}
	initial, err := platformtemporal.ReadRuntimeSecretFile(descriptor.PublisherCredentialFile, 4089)
	if err != nil || len(initial) < 32 {
		return invalid()
	}
	for _, character := range []byte(initial) {
		if character <= 32 || character >= 127 {
			return invalid()
		}
	}
	credentialFile := descriptor.PublisherCredentialFile
	publisher, err := holdingsops.NewPublicationHTTPClient(holdingsops.PublicationHTTPConfig{
		Origin: descriptor.PublisherOrigin,
		Client: &http.Client{},
		Credential: func(ctx context.Context) (string, error) {
			if ctx.Err() != nil {
				return "", ctx.Err()
			}
			value, err := platformtemporal.ReadRuntimeSecretFile(credentialFile, 4089)
			if err != nil {
				return "", holdingsops.ErrUnavailable
			}
			if len(value) < 32 {
				return "", holdingsops.ErrScope
			}
			return value, nil
		},
	})
	if err != nil {
		return invalid()
	}
	store, err := platformpostgres.NewHoldingsOperationStore(pool)
	if err != nil {
		return invalid()
	}
	bindings := make([]holdingsops.PublicationBinding, 0, len(descriptor.Authorities))
	for _, configured := range descriptor.Authorities {
		authority, err := holdingsops.NewAuthority(configured.OwnerSubject, configured.Producer, configured.Roots)
		if err != nil {
			return invalid()
		}
		service, err := holdingsops.NewService(store, authority, nil)
		if err != nil {
			return invalid()
		}
		bindings = append(bindings, holdingsops.PublicationBinding{Service: service, Publisher: publisher})
	}
	publication, err := holdingsops.NewPublicationWorker(bindings)
	if err != nil {
		return invalid()
	}
	check, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	var role string
	if pool.QueryRow(check, "SELECT current_user").Scan(&role) != nil || role != descriptor.ExpectedDatabaseRole {
		return invalid()
	}
	if holdingsops.RegisterPublication(worker, publication) != nil {
		return invalid()
	}
	return nil
}

// readHoldingsPublicationDescriptor loads one fixed regular UTF-8 JSON file.
// Error text carries neither its location nor the dedicated credential reference.
func readHoldingsPublicationDescriptor(filename string, out *holdingsPublicationDescriptor) error {
	if !filepath.IsAbs(filename) {
		return holdingsops.ErrInvalid
	}
	info, err := os.Lstat(filename)
	if err != nil || !info.Mode().IsRegular() {
		return holdingsops.ErrUnavailable
	}
	file, err := os.Open(filename)
	if err != nil {
		return holdingsops.ErrUnavailable
	}
	defer file.Close()
	opened, err := file.Stat()
	if err != nil || !opened.Mode().IsRegular() || !os.SameFile(info, opened) {
		return holdingsops.ErrUnavailable
	}
	raw, err := io.ReadAll(io.LimitReader(file, holdingsPublicationDescriptorLimit+1))
	if err != nil || len(raw) == 0 || len(raw) > holdingsPublicationDescriptorLimit || !utf8.Valid(raw) {
		return holdingsops.ErrInvalid
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if decoder.Decode(out) != nil || decoder.Decode(new(any)) != io.EOF {
		return holdingsops.ErrInvalid
	}
	return nil
}
