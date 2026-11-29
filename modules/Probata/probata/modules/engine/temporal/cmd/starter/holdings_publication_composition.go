// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/netip"
	"os"
	"path/filepath"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/Cursedpotential/probata/engine/holdingsops"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"github.com/Cursedpotential/probata/engine/servicepeer"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"github.com/Cursedpotential/probata/engine/tsnetlisten"
	"github.com/jackc/pgx/v5/pgxpool"
	"go.temporal.io/sdk/client"
)

const holdingsOperationsDescriptorEnv = "HOLDINGS_OPERATIONS_CONFIG_FILE"
const holdingsOperationsDescriptorLimit = 128 * 1024

// holdingsOperationsDescriptor is trusted deployment configuration, never a
// request body. It supplies references only; no production identity is defaulted.
// Exactly one existing starter instance may set dispatch_owner=true. Other
// replicas may mount the same authenticated API without running a second scan.
type holdingsOperationsDescriptor struct {
	ExpectedDatabaseRole   string             `json:"expected_database_role"`
	OwnerSubject           string             `json:"owner_subject"`
	Producer               string             `json:"producer"`
	Roots                  []holdingsops.Root `json:"roots"`
	DirectPeers            []string           `json:"direct_peers"`
	ProducerCredentialFile string             `json:"producer_credential_file"`
	DispatchOwner          *bool              `json:"dispatch_owner"`
}

// mountHoldingsOperationsRoutes composes the existing producer API and optional
// single dispatch owner. Inputs: existing routes/pool/Temporal client and trusted
// descriptor. Effects when configured: bounded local config/credential reads and
// one role check on the existing pool; no provider call, DDL or workflow start.
// An unset descriptor leaves the feature unmounted. Invalid enabled config fails.
func mountHoldingsOperationsRoutes(ctx context.Context, existing http.Handler, pool *pgxpool.Pool, temporalClient client.Client, queue string, tsnetEnabled bool) (http.Handler, func(context.Context), error) {
	filename := strings.TrimSpace(os.Getenv(holdingsOperationsDescriptorEnv))
	if filename == "" {
		return existing, nil, nil
	}
	invalid := func() (http.Handler, func(context.Context), error) {
		return nil, nil, errors.New("holdings operations bootstrap is unavailable or invalid")
	}
	if existing == nil || pool == nil || temporalClient == nil || queue == "" || !tsnetEnabled {
		return invalid()
	}
	// The normal existing tsnet service is HTTPS443. The legacy plain-node/host
	// listener is not an acceptable remote producer transport.
	if tsnetlisten.FromEnv(tsnetlisten.ProfferStarter).TailscaleService == "-" {
		return invalid()
	}
	var descriptor holdingsOperationsDescriptor
	if readHoldingsOperationsDescriptor(filename, &descriptor) != nil {
		return invalid()
	}
	if descriptor.DispatchOwner == nil {
		return invalid()
	}
	if descriptor.ExpectedDatabaseRole == "" || len(descriptor.ExpectedDatabaseRole) > 63 ||
		strings.TrimSpace(descriptor.ExpectedDatabaseRole) != descriptor.ExpectedDatabaseRole {
		return invalid()
	}
	authority, err := holdingsops.NewAuthority(descriptor.OwnerSubject, descriptor.Producer, descriptor.Roots)
	if err != nil {
		return invalid()
	}
	if len(descriptor.DirectPeers) == 0 || len(descriptor.DirectPeers) > 64 {
		return invalid()
	}
	networks, err := servicepeer.FromEnvironment()
	if err != nil {
		return invalid()
	}
	peers := map[netip.Addr]struct{}{}
	for _, literal := range descriptor.DirectPeers {
		peer, parseErr := netip.ParseAddr(literal)
		if parseErr != nil || peer.Zone() != "" || peer.String() != literal {
			return invalid()
		}
		peer = peer.Unmap()
		if !networks.Allows(netip.AddrPortFrom(peer, 1).String()) {
			return invalid()
		}
		if _, duplicate := peers[peer]; duplicate {
			return invalid()
		}
		peers[peer] = struct{}{}
	}
	credential, err := platformtemporal.ReadRuntimeSecretFile(descriptor.ProducerCredentialFile, 4096)
	if err != nil {
		return invalid()
	}
	store, err := platformpostgres.NewHoldingsOperationStore(pool)
	if err != nil {
		return invalid()
	}
	service, err := holdingsops.NewService(store, authority, nil)
	if err != nil {
		return invalid()
	}
	admit := func(ctx context.Context, peer netip.Addr) error {
		if ctx.Err() != nil {
			return ctx.Err()
		}
		if _, allowed := peers[peer.Unmap()]; !allowed {
			return holdingsops.ErrScope
		}
		return nil
	}
	handler, err := runtimeapi.NewAuthenticatedHoldingsOperationsHTTPHandler(service, []byte(credential), admit)
	if err != nil {
		return invalid()
	}
	check, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	var role string
	if pool.QueryRow(check, "SELECT current_user").Scan(&role) != nil || role != descriptor.ExpectedDatabaseRole {
		return invalid()
	}
	var recover func(context.Context)
	if *descriptor.DispatchOwner {
		dispatcher, err := holdingsops.NewPublicationDispatcher(store, temporalClient, []*holdingsops.Service{service}, holdingsops.PublicationDispatchConfig{TaskQueue: queue})
		if err != nil {
			return invalid()
		}
		recover = holdingsPublicationRecovery(dispatcher)
	}
	routes := handler.Routes()
	mux := http.NewServeMux()
	mux.Handle("/holdings/operations", routes)
	mux.Handle("/holdings/operations/", routes)
	mux.Handle("/", existing)
	return mux, recover, nil
}

// readHoldingsOperationsDescriptor accepts one bounded regular UTF-8 JSON file.
// File errors never include the configured path or credential reference in logs.
func readHoldingsOperationsDescriptor(filename string, out *holdingsOperationsDescriptor) error {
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
	raw, err := io.ReadAll(io.LimitReader(file, holdingsOperationsDescriptorLimit+1))
	if err != nil || len(raw) == 0 || len(raw) > holdingsOperationsDescriptorLimit || !utf8.Valid(raw) {
		return holdingsops.ErrInvalid
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if decoder.Decode(out) != nil || decoder.Decode(new(any)) != io.EOF {
		return holdingsops.ErrInvalid
	}
	return nil
}

// holdingsPublicationRecovery gives both durable queues a bounded fair sweep.
// Inputs: existing lifecycle context. Effects: metadata reads, publication-only
// Temporal wakeups and accepted-dispatch receipts; never provider retries.
func holdingsPublicationRecovery(dispatcher *holdingsops.PublicationDispatcher) func(context.Context) {
	return func(ctx context.Context) {
		var outboxCursor, publicationCursor string
		backoff := 10 * time.Second
		for ctx.Err() == nil {
			failed := false
			for _, scan := range []struct {
				name   string
				cursor *string
				run    func(context.Context, string, int) (holdingsops.PublicationRecoveryPage, error)
			}{
				{"outbox", &outboxCursor, dispatcher.DispatchPending},
				{"publication", &publicationCursor, dispatcher.RecoverPending},
			} {
				if ctx.Err() != nil {
					return
				}
				page, err := scan.run(ctx, *scan.cursor, 16)
				*scan.cursor = page.NextAfterOperationID
				if ctx.Err() != nil {
					return
				}
				if err != nil {
					failed = true
					slog.Warn("holdings publication scan unavailable", "queue", scan.name)
				}
				for _, outcome := range page.Outcomes {
					if outcome.State == "unavailable" {
						failed = true
					}
					if outcome.State == "blocked" || outcome.State == "unavailable" {
						slog.Warn("holdings publication requires attention", "queue", scan.name,
							"operation_id", outcome.OperationID, "state", outcome.State,
							"code", outcome.Code, "phase", outcome.BlockedPhase)
					}
				}
			}
			if failed {
				backoff *= 2
				if backoff > time.Minute {
					backoff = time.Minute
				}
			} else {
				backoff = 10 * time.Second
			}
			timer := time.NewTimer(backoff)
			select {
			case <-ctx.Done():
				timer.Stop()
				return
			case <-timer.C:
			}
		}
	}
}
