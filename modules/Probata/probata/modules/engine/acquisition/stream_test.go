// Byline: Claude Code · Opus 5.5 · 2026-11-04 (copy-free acquisition).
package acquisition

import (
	"context"
	"crypto/sha256"
	"io"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/stretchr/testify/require"
)

func TestStreamingObjectResolverPinsTheProviderVersionAndKeepsNoCopy(t *testing.T) {
	f := &versionGetter{returned: "v+1/2"}
	resolver, err := newStreamingObjectStorageResolver("b2", f)
	require.NoError(t, err)

	result, err := resolver(t.Context(), proffer.Ref("b2://bucket/dir/source.pdf"))
	require.NoError(t, err)
	want := sha256.Sum256([]byte("exact retained version"))
	require.Equal(t, want[:], result.ContentSHA256)
	require.Equal(t, int64(len("exact retained version")), result.ByteLength)
	require.Equal(t, storageClassObjectStore, result.StorageClass)
	require.Equal(t, "b2://bucket/dir/source.pdf?versionId=v%2B1%2F2", result.ObjectURI)

	// Opening the pinned URI asks the provider for exactly that version.
	open := objectStoreOpener(map[string]objectStorageGetter{"b2": f})
	body, err := open(t.Context(), result.ObjectURI)
	require.NoError(t, err)
	got, err := io.ReadAll(body)
	require.NoError(t, err)
	require.Equal(t, "exact retained version", string(got))
	require.Equal(t, "v+1/2", f.requested)

	_, err = open(t.Context(), "r2://bucket/key")
	require.ErrorContains(t, err, "no object store configured")
}

func TestStreamingObjectResolverChecksARequestedVersion(t *testing.T) {
	f := &versionGetter{returned: "other"}
	resolver, err := newStreamingObjectStorageResolver("b2", f)
	require.NoError(t, err)
	_, err = resolver(t.Context(), proffer.Ref("b2://bucket/source.pdf?versionId=wanted"))
	require.ErrorContains(t, err, "different object version")
}

func TestStreamingObjectResolverLeavesUnversionedObjectsUnpinned(t *testing.T) {
	f := &versionGetter{returned: "null"}
	resolver, err := newStreamingObjectStorageResolver("r2", f)
	require.NoError(t, err)
	result, err := resolver(t.Context(), proffer.Ref("r2://bucket/source.pdf"))
	require.NoError(t, err)
	require.Equal(t, "r2://bucket/source.pdf", result.ObjectURI)
}

func TestCombineOpenersPicksTheLongestMatchingPrefix(t *testing.T) {
	hit := ""
	open := CombineOpeners(map[string]Opener{
		"b2://": func(_ context.Context, _ string) (io.ReadCloser, error) { hit = "b2"; return io.NopCloser(nil), nil },
		"http://origin/acquisition/upload/": func(_ context.Context, _ string) (io.ReadCloser, error) {
			hit = "upload"
			return io.NopCloser(nil), nil
		},
	})
	_, err := open(t.Context(), "b2://bucket/key")
	require.NoError(t, err)
	require.Equal(t, "b2", hit)
	_, err = open(t.Context(), "http://origin/acquisition/upload/abc")
	require.NoError(t, err)
	require.Equal(t, "upload", hit)
	_, err = open(t.Context(), "ftp://x")
	require.Error(t, err)
}
