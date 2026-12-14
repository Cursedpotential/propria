// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C; moved here from the deleted starter).

package profferworker

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"strings"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/smsraw"
)

type gdriveSMSClient struct {
	client *acquisition.GDriveClient
}

func (g *gdriveSMSClient) PutArtifact(ctx context.Context, key, mime string, body io.Reader, size int64) (string, error) {
	return g.client.PutObject(ctx, key, mime, body, size)
}

func (g *gdriveSMSClient) GetObject(ctx context.Context, in *s3.GetObjectInput, _ ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	key := aws.ToString(in.Key)
	versionID := aws.ToString(in.VersionId)
	byteRange := aws.ToString(in.Range)
	var (
		body io.ReadCloser
		size int64
		err  error
	)
	if byteRange != "" {
		body, size, err = g.client.OpenObjectRange(ctx, key, versionID, byteRange)
	} else {
		body, size, err = g.client.OpenObject(ctx, key, versionID)
	}
	if err != nil {
		return nil, err
	}
	out := &s3.GetObjectOutput{
		Body:      body,
		VersionId: aws.String(versionID),
	}
	if size >= 0 {
		out.ContentLength = aws.Int64(size)
	}
	return out, nil
}

// smsRawService reads versioned backups from a configured store and writes attachments
// through the existing Surreal Cell bucket.
func smsRawService(source smsraw.SourceStore, stores objectstores.Stores) (*smsraw.Service, error) {
	url := strings.TrimSpace(os.Getenv("SMSRAW_SURREAL_URL"))
	if url == "" {
		return nil, nil
	}
	user, pass := os.Getenv("SMSRAW_SURREAL_USER"), os.Getenv("SMSRAW_SURREAL_PASSWORD")
	if user == "" || pass == "" {
		return nil, errors.New("sms raw needs SMSRAW_SURREAL_USER and SMSRAW_SURREAL_PASSWORD")
	}
	ns, db := os.Getenv("SMSRAW_SURREAL_NS"), os.Getenv("SMSRAW_SURREAL_DB")
	if ns == "" || db == "" {
		return nil, errors.New("sms raw needs SMSRAW_SURREAL_NS and SMSRAW_SURREAL_DB")
	}
	credPath, ok := stores[source.Scheme]
	if !ok {
		return nil, fmt.Errorf("sms raw needs a %s object store in OBJECT_STORES_JSON", source.Scheme)
	}
	var client smsraw.S3
	if source.Scheme == "gdrive" || acquisition.IsGDriveCredentialFile(credPath) {
		gcfg, err := acquisition.LoadGDriveConfigFile(credPath)
		if err != nil {
			return nil, err
		}
		gc, err := acquisition.NewGDriveClient(gcfg)
		if err != nil {
			return nil, err
		}
		client = &gdriveSMSClient{client: gc}
	} else {
		cfg, err := acquisition.LoadObjectStorageConfigFile(credPath)
		if err != nil {
			return nil, err
		}
		s3c, err := acquisition.NewS3Client(cfg)
		if err != nil {
			return nil, err
		}
		client = s3c
	}
	return smsraw.New(smsraw.Config{Scheme: source.Scheme, Bucket: source.Bucket, CacheRoot: strings.TrimSpace(os.Getenv("SMSRAW_CACHE_ROOT")),
		Surreal: rawcopy.Target{URL: url, Namespace: ns, Database: db, User: user, Pass: pass}}, client)
}

// registerSMSRaw installs the SMS workflows when the service is configured; otherwise the lane is skipped loudly.
func registerSMSRaw(registrar smsraw.Registrar) {
	scheme, bucket, err := objectstores.RequirePrimary()
	if err != nil {
		skipLane("sms raw copy", err)
		return
	}
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		skipLane("sms raw copy", err)
		return
	}
	primary := smsraw.SourceStore{Scheme: scheme, Bucket: bucket}
	svc, err := smsRawService(primary, stores)
	if err != nil {
		skipLane("sms raw copy (SMSRAW_*)", err)
		return
	}
	if svc == nil {
		skipLane("sms raw copy (SMSRAW_*)", errors.New("SMSRAW_SURREAL_URL is not set"))
		return
	}
	services := map[smsraw.SourceStore]*smsraw.Service{primary: svc}
	upload := smsraw.SourceStore{Scheme: objectstores.UploadScheme(), Bucket: objectstores.UploadBucket()}
	if upload != primary {
		uploadSvc, uploadErr := smsRawService(upload, stores)
		if uploadErr != nil {
			skipLane("sms raw copy from upload storage", uploadErr)
		} else if uploadSvc != nil {
			services[upload] = uploadSvc
		}
	}
	smsraw.Register(registrar, smsraw.Activities{ResolveStore: func(source smsraw.SourceStore) (*smsraw.Service, error) {
		if selected := services[source]; selected != nil {
			return selected, nil
		}
		return nil, fmt.Errorf("SMS source store %s:%s is unavailable", source.Scheme, source.Bucket)
	}})
}
