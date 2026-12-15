package acquisition

import (
	"context"
	"fmt"
	"sync"

	"github.com/aws/aws-sdk-go-v2/service/s3"
)

// LazyObjectClient is an S3 client whose credential file is read on first use, not at worker boot.
// Inputs: the credential file path of one configured object store. Outputs: GetObject and HeadObject like *s3.Client.
// Effects: the first call reads the file and builds the client; a failed load is returned to that caller with the file
// path named and is retried on the next call, so fixing the file needs no restart. Choose it wherever a missing or bad
// object-store credential must not stop a service from starting.
type LazyObjectClient struct {
	scheme, path string
	mu           sync.Mutex
	client       *s3.Client
	drive        *GDriveClient
}

// openDrive loads the configured OAuth credentials only when the worker needs Drive.
func (l *LazyObjectClient) openDrive() (*GDriveClient, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.drive == nil {
		cfg, err := LoadGDriveConfigFile(l.path)
		if err != nil {
			return nil, err
		}
		client, err := NewGDriveClient(cfg)
		if err != nil {
			return nil, err
		}
		l.drive = client
	}
	return l.drive, nil
}

// NewLazyObjectClient records where the credentials live without reading them.
// Inputs: store scheme (for messages) and credential file path. Outputs: the lazy client. Effects: none.
func NewLazyObjectClient(scheme, path string) *LazyObjectClient {
	return &LazyObjectClient{scheme: scheme, path: path}
}

// open returns the cached client or loads it, naming the scheme and file when loading fails.
func (l *LazyObjectClient) open() (*s3.Client, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.client != nil {
		return l.client, nil
	}
	cfg, err := LoadObjectStorageConfigFile(l.path)
	if err != nil {
		return nil, fmt.Errorf("object store %q: fix the credential file %s: %w", l.scheme, l.path, err)
	}
	client, err := NewS3Client(cfg)
	if err != nil {
		return nil, fmt.Errorf("object store %q: credential file %s is invalid: %w", l.scheme, l.path, err)
	}
	l.client = client
	return client, nil
}

// GetObject reads one object, opening the client first if needed.
// Inputs: the S3 request. Outputs: the S3 response or the credential or provider error. Effects: one provider GET.
func (l *LazyObjectClient) GetObject(ctx context.Context, in *s3.GetObjectInput, opts ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	client, err := l.open()
	if err != nil {
		return nil, err
	}
	return client.GetObject(ctx, in, opts...)
}

// HeadObject reads one object's metadata, opening the client first if needed.
// Inputs: the S3 request. Outputs: the S3 response or the credential or provider error. Effects: one provider HEAD.
func (l *LazyObjectClient) HeadObject(ctx context.Context, in *s3.HeadObjectInput, opts ...func(*s3.Options)) (*s3.HeadObjectOutput, error) {
	client, err := l.open()
	if err != nil {
		return nil, err
	}
	return client.HeadObject(ctx, in, opts...)
}
