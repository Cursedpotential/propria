package profferworker

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"path/filepath"
	"time"

	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/placementio"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/jackc/pgx/v5/pgxpool"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	holdingsCopyWorkflow = "HoldingsTask67CopyCanary"
	holdingsCopyID       = "holdings-task67-copy-canary-v1"
	holdingsCopyMember   = "holdings_task67_copy_member"
	holdingsVerifyMember = "holdings_task67_verify_member"
	holdingsPublish      = "holdings_task67_publish"
	holdingsBucket       = "salem-data"
	holdingsSource       = "holdings-evaluation-task24-20261128-51cebd16bb/package/"
	holdingsDestination  = "holdings-task67-transfer-canary/"
	holdingsPlanSHA256   = "a955c8f542d27f302aaf4d45fe34b482599a1ae4d339b5f12b11d024bb7bf366"
)

type holdingsMember struct {
	Path          string
	SourceVersion string
	SHA256        string
	Bytes         int64
}

// The approved plan pins exactly these three public files and no other inputs.
var holdingsMembers = [...]holdingsMember{
	{"SHA256SUMS", "4_z114e88e7f165bde198f00913_f112aafcfb347827a_d20261128_m091339_c004_v0402005_t0000_u01795857219512", "5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a", 177},
	{"docs/README.md", "4_z114e88e7f165bde198f00913_f112aafcfb3478282_d20261128_m091339_c004_v0402005_t0005_u01795857219805", "9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79", 14854},
	{"sd-server-linux-x86_64.tar.gz", "4_z114e88e7f165bde198f00913_f10590ccdb4bfca57_d20261128_m091339_c004_v0402009_t0037_u01795857219597", "1faa857b474f1f41d6a77b1a0f530b88d2e2ea674a7e400aea2371534c811ef6", 19439662},
}

type holdingsCopyPin struct {
	Index       int
	Destination placement.Location
}

type holdingsCopyReceipt struct {
	WorkflowID string                      `json:"workflow_id"`
	RunID      string                      `json:"run_id"`
	PlanSHA256 string                      `json:"plan_sha256"`
	Members    []holdingsCopyReceiptMember `json:"members"`
}

type holdingsCopyReceiptMember struct {
	Path        string             `json:"path"`
	SHA256      string             `json:"sha256"`
	Bytes       int64              `json:"bytes"`
	Source      placement.Location `json:"source"`
	Destination placement.Location `json:"destination"`
}

func holdingsFixtureWorkflow(ctx workflow.Context) (holdingsCopyReceipt, error) {
	var receipt holdingsCopyReceipt
	if workflow.GetInfo(ctx).WorkflowExecution.ID != holdingsCopyID {
		return receipt, temporal.NewNonRetryableApplicationError("unexpected Holdings workflow ID", "HoldingsScope", nil)
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 5 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 3},
	})
	pins := make([]holdingsCopyPin, 0, len(holdingsMembers))
	for index := range holdingsMembers {
		var pin holdingsCopyPin
		if err := workflow.ExecuteActivity(ctx, holdingsCopyMember, index).Get(ctx, &pin); err != nil {
			return receipt, err
		}
		if err := workflow.ExecuteActivity(ctx, holdingsVerifyMember, pin).Get(ctx, nil); err != nil {
			return receipt, err
		}
		pins = append(pins, pin)
	}
	err := workflow.ExecuteActivity(ctx, holdingsPublish, pins).Get(ctx, &receipt)
	return receipt, err
}

type holdingsCopyActivities struct {
	pool    *pgxpool.Pool
	store   smsthreads.S3Store
	scratch string
}

func registerHoldingsCopy(registrar placement.Registrar, pool *pgxpool.Pool, scratch string, resolve func(string) (smsthreads.ObjectStore, error)) {
	if resolve == nil {
		return
	}
	store, err := resolve("b2")
	if err != nil {
		return
	}
	b2, ok := store.(smsthreads.S3Store)
	if !ok || b2.Client == nil || !filepath.IsAbs(scratch) {
		return
	}
	activities := holdingsCopyActivities{pool: pool, store: b2, scratch: filepath.Join(scratch, "holdings-task67")}
	registrar.RegisterWorkflowWithOptions(holdingsFixtureWorkflow, workflow.RegisterOptions{Name: holdingsCopyWorkflow})
	registrar.RegisterActivityWithOptions(activities.copy, activity.RegisterOptions{Name: holdingsCopyMember})
	registrar.RegisterActivityWithOptions(activities.verify, activity.RegisterOptions{Name: holdingsVerifyMember})
	registrar.RegisterActivityWithOptions(activities.publish, activity.RegisterOptions{Name: holdingsPublish})
}

func holdingsScope(ctx context.Context, index int) error {
	if activity.GetInfo(ctx).WorkflowExecution.ID != holdingsCopyID || index < 0 || index >= len(holdingsMembers) {
		return temporal.NewNonRetryableApplicationError("selection is outside the approved Holdings package", "HoldingsScope", nil)
	}
	return nil
}

func holdingsLocations(member holdingsMember) (placement.Location, placement.Location) {
	return placement.Location{Provider: "b2", Bucket: holdingsBucket, Key: holdingsSource + member.Path, VersionID: member.SourceVersion},
		placement.Location{Provider: "b2", Bucket: holdingsBucket, Key: holdingsDestination + member.Path}
}

func (a holdingsCopyActivities) versions(ctx context.Context, key string) ([]string, error) {
	list, err := a.store.Client.ListObjectVersions(ctx, &s3.ListObjectVersionsInput{
		Bucket: aws.String(holdingsBucket), Prefix: aws.String(key), MaxKeys: aws.Int32(2),
	})
	if err != nil {
		return nil, err
	}
	var versions []string
	if aws.ToBool(list.IsTruncated) {
		return nil, placement.ErrConflict
	}
	for _, marker := range list.DeleteMarkers {
		if aws.ToString(marker.Key) == key {
			return nil, placement.ErrConflict
		}
	}
	for _, version := range list.Versions {
		if aws.ToString(version.Key) == key {
			versions = append(versions, aws.ToString(version.VersionId))
		}
	}
	return versions, nil
}

func (a holdingsCopyActivities) copy(ctx context.Context, index int) (holdingsCopyPin, error) {
	var pin holdingsCopyPin
	if err := holdingsScope(ctx, index); err != nil {
		return pin, err
	}
	member := holdingsMembers[index]
	src, dst := holdingsLocations(member)
	provider := placementio.Provider{
		Stores: map[string]placementio.ObjectAPI{"b2": a.store.Client}, ScratchRoot: a.scratch, MaxBytes: member.Bytes,
		ClaimWrite: func(ctx context.Context, token string, dest placement.Location, digest string, size int64) (bool, error) {
			result, err := a.pool.Exec(ctx, `INSERT INTO intake.holdings_transfer_write_attempt
				(destination_key, workflow_id, sha256, size_bytes) VALUES ($1,$2,$3,$4)
				ON CONFLICT (destination_key) DO NOTHING`, dest.Key, holdingsCopyID, digest, size)
			return result.RowsAffected() == 1, err
		},
		Lock: func(ctx context.Context, key string, effect func() error) error {
			tx, err := a.pool.Begin(ctx)
			if err != nil {
				return err
			}
			defer func() {
				release, cancel := context.WithTimeout(context.WithoutCancel(ctx), 5*time.Second)
				defer cancel()
				_ = tx.Rollback(release)
			}()
			if _, err := tx.Exec(ctx, "SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", key); err != nil {
				return err
			}
			versions, err := a.versions(ctx, dst.Key)
			if err != nil {
				return err
			}
			if len(versions) > 1 {
				return placement.ErrConflict
			}
			if len(versions) == 1 {
				current, err := a.store.HeadVersion(ctx, dst.Bucket, dst.Key)
				if err != nil || current.VersionID != versions[0] {
					return placement.ErrConflict
				}
			}
			return effect()
		},
	}
	out, err := provider.Copy(ctx, src, dst, fmt.Sprintf("%s:%d", holdingsCopyID, index), member.SHA256, member.Bytes)
	if errors.Is(err, placement.ErrConflict) {
		return pin, temporal.NewNonRetryableApplicationError("conflicting destination or unresolved prior write", "HoldingsConflict", err)
	}
	return holdingsCopyPin{Index: index, Destination: out}, err
}

func (a holdingsCopyActivities) verify(ctx context.Context, pin holdingsCopyPin) error {
	if err := holdingsScope(ctx, pin.Index); err != nil {
		return err
	}
	member := holdingsMembers[pin.Index]
	_, dst := holdingsLocations(member)
	dst.VersionID = pin.Destination.VersionID
	if dst != pin.Destination || dst.VersionID == "" {
		return placement.ErrConflict
	}
	versions, err := a.versions(ctx, dst.Key)
	if err != nil {
		return err
	}
	if len(versions) != 1 || versions[0] != dst.VersionID {
		return placement.ErrConflict
	}
	stream, err := a.store.OpenVersion(ctx, dst.Bucket, dst.Key, dst.VersionID)
	if err != nil {
		return err
	}
	defer stream.Close()
	digest := sha256.New()
	n, err := io.Copy(digest, io.LimitReader(stream, member.Bytes+1))
	if err != nil {
		return err
	}
	if n != member.Bytes || fmt.Sprintf("%x", digest.Sum(nil)) != member.SHA256 {
		return placement.ErrConflict
	}
	return nil
}

func (a holdingsCopyActivities) publish(ctx context.Context, pins []holdingsCopyPin) (holdingsCopyReceipt, error) {
	var readback holdingsCopyReceipt
	if err := holdingsScope(ctx, 0); err != nil {
		return readback, err
	}
	if len(pins) != len(holdingsMembers) {
		return readback, placement.ErrConflict
	}
	receipt := holdingsCopyReceipt{WorkflowID: holdingsCopyID, RunID: activity.GetInfo(ctx).WorkflowExecution.RunID, PlanSHA256: holdingsPlanSHA256}
	for index, pin := range pins {
		if pin.Index != index {
			return readback, placement.ErrConflict
		}
		if err := a.verify(ctx, pin); err != nil {
			return readback, err
		}
		member := holdingsMembers[index]
		source, _ := holdingsLocations(member)
		receipt.Members = append(receipt.Members, holdingsCopyReceiptMember{member.Path, member.SHA256, member.Bytes, source, pin.Destination})
	}
	payload, err := json.Marshal(receipt)
	if err != nil {
		return readback, err
	}
	if _, err = a.pool.Exec(ctx, `INSERT INTO intake.holdings_transfer_publication (workflow_id, receipt)
		VALUES ($1,$2::jsonb) ON CONFLICT (workflow_id) DO NOTHING`, holdingsCopyID, string(payload)); err != nil {
		return readback, err
	}
	var stored []byte
	if err = a.pool.QueryRow(ctx, `SELECT receipt FROM intake.holdings_transfer_publication
		WHERE workflow_id=$1 AND receipt=$2::jsonb`, holdingsCopyID, string(payload)).Scan(&stored); err != nil {
		return readback, err
	}
	err = json.Unmarshal(stored, &readback)
	return readback, err
}
