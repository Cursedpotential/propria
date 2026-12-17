// Shared worker-facing storage built from the configured provider registry.
package acquisition

import (
	"context"
	"errors"
	"fmt"
	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"io"
	"net/url"
	"sort"
)

type VersionStore interface {
	smsthreads.ObjectStore
	OpenVersion(context.Context, string, string, string) (io.ReadCloser, error)
	PutRecoveredVersion(context.Context, string, string, io.ReadSeeker, int64, string, string, func(int64)) (string, error)
}

func PrimaryStore() (VersionStore, error) {
	scheme, _, err := objectstores.RequirePrimary()
	if err != nil {
		return nil, err
	}
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		return nil, err
	}
	return RegisteredStore(stores, scheme)
}

func RegisteredStore(stores objectstores.Stores, scheme string) (VersionStore, error) {
	file, ok := stores[scheme]
	if !ok || !objectstores.IsSupportedPrimaryScheme(scheme) {
		return nil, fmt.Errorf("unconfigured object store %q", scheme)
	}
	if scheme == "gdrive" {
		cfg, err := LoadGDriveConfigFile(file)
		if err != nil {
			return nil, err
		}
		c, err := NewGDriveClient(cfg)
		if err != nil {
			return nil, err
		}
		return &driveStore{c}, nil
	}
	cfg, err := LoadObjectStorageConfigFile(file)
	if err != nil {
		return nil, err
	}
	c, err := NewS3Client(cfg)
	if err != nil {
		return nil, err
	}
	return smsthreads.S3Store{Client: c}, nil
}

type driveStore struct{ c *GDriveClient }

func (d *driveStore) check(bucket string) error {
	if bucket != "" && ((objectstores.PrimaryScheme() == "gdrive" && bucket == objectstores.PrimaryBucket()) || (objectstores.UploadScheme() == "gdrive" && bucket == objectstores.UploadBucket())) {
		return nil
	}
	return errors.New("unconfigured Drive bucket")
}

func (d *driveStore) Open(ctx context.Context, bucket, key string) (io.ReadCloser, error) {
	if err := d.check(bucket); err != nil {
		return nil, err
	}
	body, _, err := d.c.OpenObject(ctx, key, "")
	return body, err
}
func (d *driveStore) Put(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, media string) error {
	if err := d.check(bucket); err != nil {
		return err
	}
	_, err := d.c.PutObject(ctx, key, media, body, size)
	return err
}
func (d *driveStore) Exists(ctx context.Context, bucket, key string) (bool, error) {
	_, err := d.HeadVersion(ctx, bucket, key)
	if errors.Is(err, smsthreads.ErrRecoveredVersionNotFound) {
		return false, nil
	}
	return err == nil, err
}
func (d *driveStore) HeadVersion(ctx context.Context, bucket, key string) (smsthreads.ObjectVersion, error) {
	var v smsthreads.ObjectVersion
	if err := d.check(bucket); err != nil {
		return v, err
	}
	f, err := d.c.statPath(ctx, key)
	if errors.Is(err, errGDriveNotFound) {
		return v, smsthreads.ErrRecoveredVersionNotFound
	}
	if err != nil {
		return v, err
	}
	if f.Trashed || f.Size == nil || *f.Size < 0 || f.ID == "" || f.HeadRevisionID == "" {
		return v, errors.New("missing Drive file identity")
	}
	return smsthreads.ObjectVersion{VersionID: f.ID + ":" + f.HeadRevisionID, Size: int64(*f.Size)}, nil
}
func (d *driveStore) OpenVersion(ctx context.Context, bucket, key, version string) (io.ReadCloser, error) {
	id, rev, err := parseGDriveVersionID(version)
	if err != nil || rev == "" {
		return nil, errors.New("exact Drive revision required")
	}
	head, err := d.HeadVersion(ctx, bucket, key)
	if err != nil {
		return nil, err
	}
	current, _, err := parseGDriveVersionID(head.VersionID)
	if err != nil || current != id {
		return nil, smsthreads.ErrRecoveredVersionMismatch
	}
	body, _, err := d.c.OpenObject(ctx, key, version)
	return body, err
}
func (d *driveStore) CreateVersion(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, media string) (string, error) {
	if err := d.check(bucket); err != nil {
		return "", err
	}
	return d.c.writeObject(ctx, key, media, body, size, true)
}
func (d *driveStore) PutRecoveredVersion(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, media, digest string, progress func(int64)) (string, error) {
	return smsthreads.RecoverVersion(ctx, d, bucket, key, body, size, media, digest, progress)
}

// Refuse partial histories when a placement cannot be checked for races.
func (d *driveStore) PlacementVersions(ctx context.Context, bucket, key string) ([]string, error) {
	v, err := d.HeadVersion(ctx, bucket, key)
	if errors.Is(err, smsthreads.ErrRecoveredVersionNotFound) {
		return []string{}, nil
	}
	if err != nil {
		return nil, err
	}
	id, _, err := parseGDriveVersionID(v.VersionID)
	if err != nil {
		return nil, err
	}
	var page struct {
		Revisions []gdriveRevisionMeta `json:"revisions"`
		Next      string               `json:"nextPageToken"`
	}
	if err := d.c.getJSON(ctx, d.c.cfg.APIBase+"/drive/v3/files/"+url.PathEscape(id)+"/revisions?pageSize=64&fields=nextPageToken,revisions(id)", &page); err != nil {
		return nil, err
	}
	if page.Next != "" || len(page.Revisions) == 0 || len(page.Revisions) > 64 {
		return nil, errors.New("Drive revision history incomplete")
	}
	versions := make([]string, 0, len(page.Revisions))
	found := false
	for _, r := range page.Revisions {
		if err := validateDriveID(r.ID, "revision"); err != nil {
			return nil, err
		}
		version := id + ":" + r.ID
		found = found || version == v.VersionID
		versions = append(versions, version)
	}
	if !found {
		return nil, errors.New("Drive head changed during revision check")
	}
	sort.Strings(versions)
	return versions, nil
}
