// Package rawcopy exposes SBV's SMS cache and raw thread copy to the worker (SurrealDB analysis/main).
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).
// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-21; Matt 19:01 "we use sql light as rthe cache", 21:21 "Skip
// decoding pictures"): a backup is read once into an SQLite cache; a copy publishes the chosen threads from it.
package rawcopy

import (
	"io"

	"github.com/lowcarbdev/sbv/internal"
)

type (
	// Target is the SurrealDB database the raw tables live in.
	Target = internal.SurrealTarget
	// Options describes one copy run.
	Options = internal.SurrealRunOptions
	// ArtifactWriter stores a derived file in the configured Package provider.
	ArtifactWriter = internal.ArtifactWriter
	// Summary is what a finished run reports.
	Summary = internal.SurrealRunSummary
	// CacheOptions describes one cache build.
	CacheOptions = internal.SMSCacheOptions
	// CacheSummary is what a finished cache build reports.
	CacheSummary = internal.SMSCacheSummary
	// Thread is one thread of a cache.
	Thread = internal.SMSThread
	// RangeOpener opens n bytes at an offset of the exact source object a cache was built from.
	RangeOpener = internal.RangeOpener
)

// Cache reads one backup into a new SMS cache at path, leaving every picture in the source file.
func Cache(r io.Reader, path string, o CacheOptions) (*CacheSummary, error) {
	return internal.BuildSMSCache(r, path, o)
}

// CacheSource returns what a cache records as its source (b2:<bucket>/<key>@<version>), or an error if it is unreadable.
func CacheSource(path string) (string, error) {
	return internal.SMSCacheSource(path)
}

// Threads lists a cache's threads.
func Threads(path string) ([]Thread, error) {
	return internal.ReadSMSThreads(path)
}

// ThreadKeys returns every exact message key from a processed backup.
func ThreadKeys(path string) ([]string, error) {
	return internal.SMSCacheThreadKeys(path)
}

// MatchThreadKeys returns the requested exact keys present in the SQLite cache.
func MatchThreadKeys(path string, keys []string) ([]string, error) {
	return internal.MatchSMSCacheThreadKeys(path, keys)
}

// WriteThreadIndex writes a cache's thread list as <package>/.PACK/threads.json in the cell's bucket.
func WriteThreadIndex(path string, t Target, bucket, packageDir string, writers ...ArtifactWriter) (int, error) {
	var writer ArtifactWriter
	if len(writers) != 0 {
		writer = writers[0]
	}
	return internal.WriteSMSThreadIndex(path, t, bucket, packageDir, writer)
}

// Publish copies the chosen threads of a cache into one run and puts their pictures in the cell's bucket, last.
func Publish(path string, t Target, o Options, open RangeOpener) (*Summary, error) {
	return internal.PublishSMSThreads(path, t, o, open)
}
