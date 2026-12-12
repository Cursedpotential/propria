// In-process Google Drive API v3 acquisition client and resolver.
// Resolves gdrive://<bucket>/<key>[?versionId=<fileId>:<revId>] directly via
// stdlib net/http and OAuth2 refresh-token exchange, then seals streamed bytes
// into the acquisition root without an external proxy process.
package acquisition

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
)

const (
	defaultGDriveAPIBase        = "https://www.googleapis.com"
	defaultGDriveTokenURL       = "https://oauth2.googleapis.com/token"
	defaultGDriveRootFolderID   = "root"
	gdriveTokenExpirySkew       = 60 * time.Second
	gdriveMaxRetries            = 4
	defaultGDriveRetryBaseDelay = 150 * time.Millisecond
	gdriveFolderMimeType        = "application/vnd.google-apps.folder"
	gdriveFileFields            = "id,name,mimeType,size,md5Checksum,modifiedTime,headRevisionId,trashed"
	gdriveRevisionFields        = "id,size,md5Checksum,modifiedTime"
)

var errGDriveNotFound = errors.New("acquisition: google drive resource not found")

// GDriveConfig configures an in-process Google Drive API v3 OAuth2 client.
type GDriveConfig struct {
	ClientID     string
	ClientSecret string
	RefreshToken string
	AccessToken  string
	Expiry       time.Time
	RootFolderID string
	APIBase      string
	TokenURL     string
	HTTPClient   *http.Client
}

func (c GDriveConfig) withDefaults() GDriveConfig {
	if strings.TrimSpace(c.RootFolderID) == "" {
		c.RootFolderID = defaultGDriveRootFolderID
	}
	if strings.TrimSpace(c.APIBase) == "" {
		c.APIBase = defaultGDriveAPIBase
	} else {
		c.APIBase = strings.TrimRight(strings.TrimSpace(c.APIBase), "/")
	}
	if strings.TrimSpace(c.TokenURL) == "" {
		c.TokenURL = defaultGDriveTokenURL
	} else {
		c.TokenURL = strings.TrimSpace(c.TokenURL)
	}
	return c
}

func (c GDriveConfig) validate() error {
	var problems []string
	if strings.TrimSpace(c.ClientID) == "" {
		problems = append(problems, "client_id is required")
	}
	if strings.TrimSpace(c.ClientSecret) == "" {
		problems = append(problems, "client_secret is required")
	}
	if strings.TrimSpace(c.RefreshToken) == "" {
		problems = append(problems, "refresh_token is required")
	}
	if parsed, err := url.Parse(c.APIBase); err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		problems = append(problems, "api_base must be an http(s) URL")
	}
	if parsed, err := url.Parse(c.TokenURL); err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		problems = append(problems, "token_url must be an http(s) URL")
	}
	if len(problems) > 0 {
		return fmt.Errorf("acquisition: gdrive config invalid: %s", strings.Join(problems, "; "))
	}
	return nil
}

type gdriveClientCredentials struct {
	ClientID     string `json:"client_id"`
	ClientSecret string `json:"client_secret"`
}

type gdriveTokenDocument struct {
	AccessToken  string `json:"access_token"`
	RefreshToken string `json:"refresh_token"`
	Expiry       string `json:"expiry"`
}

type gdriveCredentialDocument struct {
	Type            string                   `json:"type"`
	ClientID        string                   `json:"client_id"`
	ClientSecret    string                   `json:"client_secret"`
	Installed       *gdriveClientCredentials `json:"installed"`
	Web             *gdriveClientCredentials `json:"web"`
	RefreshToken    string                   `json:"refresh_token"`
	AccessToken     string                   `json:"access_token"`
	Expiry          string                   `json:"expiry"`
	Token           *gdriveTokenDocument     `json:"token"`
	RootFolderID    string                   `json:"root_folder_id"`
	APIBase         string                   `json:"api_base"`
	TokenURL        string                   `json:"token_url"`
	ClientFile      string                   `json:"client_file"`
	OAuthClientFile string                   `json:"oauth_client_file"`
	TokenFile       string                   `json:"token_file"`
	OAuthTokenFile  string                   `json:"oauth_token_file"`
}

func readBoundedSecretFile(path, label string) ([]byte, error) {
	trimmed := strings.TrimSpace(path)
	if trimmed == "" {
		return nil, fmt.Errorf("acquisition: %s path is required", label)
	}
	if trimmed != path || !filepath.IsAbs(path) {
		return nil, fmt.Errorf("acquisition: %s path must be absolute and unpadded", label)
	}
	info, err := os.Stat(path)
	if err != nil {
		return nil, fmt.Errorf("acquisition: stat %s: %w", label, err)
	}
	if !info.Mode().IsRegular() {
		return nil, fmt.Errorf("acquisition: %s must be a regular file", label)
	}
	if info.Size() > maxObjectStorageConfigBytes {
		return nil, fmt.Errorf("acquisition: %s file is implausibly large", label)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("acquisition: read %s: %w", label, err)
	}
	return raw, nil
}

// IsGDriveCredentialFile reports whether path is an absolute, readable Google Drive
// OAuth2 JSON credential document rather than an S3-compatible credential file.
func IsGDriveCredentialFile(path string) bool {
	return isGDriveCredentialFile(path)
}

func isGDriveCredentialFile(path string) bool {
	raw, err := readBoundedSecretFile(path, "gdrive credential")
	if err != nil {
		return false
	}
	var doc gdriveCredentialDocument
	if err := json.Unmarshal(raw, &doc); err != nil {
		return false
	}
	if strings.EqualFold(strings.TrimSpace(doc.Type), "gdrive_oauth") {
		return true
	}
	if strings.TrimSpace(doc.RefreshToken) != "" {
		return true
	}
	if doc.Token != nil && strings.TrimSpace(doc.Token.RefreshToken) != "" {
		return true
	}
	if (strings.TrimSpace(doc.ClientFile) != "" || strings.TrimSpace(doc.OAuthClientFile) != "") &&
		(strings.TrimSpace(doc.TokenFile) != "" || strings.TrimSpace(doc.OAuthTokenFile) != "") {
		return true
	}
	return false
}

func parseGDriveExpiry(raw string) time.Time {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return time.Time{}
	}
	if t, err := time.Parse(time.RFC3339Nano, raw); err == nil {
		return t
	}
	if t, err := time.Parse(time.RFC3339, raw); err == nil {
		return t
	}
	return time.Time{}
}

func applyGDriveClientDoc(cfg *GDriveConfig, doc gdriveCredentialDocument) {
	if cid := strings.TrimSpace(doc.ClientID); cid != "" {
		cfg.ClientID = cid
	}
	if cs := strings.TrimSpace(doc.ClientSecret); cs != "" {
		cfg.ClientSecret = cs
	}
	if doc.Installed != nil {
		if cid := strings.TrimSpace(doc.Installed.ClientID); cid != "" && cfg.ClientID == "" {
			cfg.ClientID = cid
		}
		if cs := strings.TrimSpace(doc.Installed.ClientSecret); cs != "" && cfg.ClientSecret == "" {
			cfg.ClientSecret = cs
		}
	}
	if doc.Web != nil {
		if cid := strings.TrimSpace(doc.Web.ClientID); cid != "" && cfg.ClientID == "" {
			cfg.ClientID = cid
		}
		if cs := strings.TrimSpace(doc.Web.ClientSecret); cs != "" && cfg.ClientSecret == "" {
			cfg.ClientSecret = cs
		}
	}
}

func applyGDriveEnvOverrides(cfg *GDriveConfig) {
	if strings.TrimSpace(cfg.RootFolderID) == "" {
		if v := strings.TrimSpace(os.Getenv("GDRIVE_ROOT_FOLDER_ID")); v != "" {
			cfg.RootFolderID = v
		}
	}
	if strings.TrimSpace(cfg.APIBase) == "" {
		if v := strings.TrimSpace(os.Getenv("GDRIVE_API_BASE")); v != "" {
			cfg.APIBase = v
		}
	}
	if strings.TrimSpace(cfg.TokenURL) == "" {
		if v := strings.TrimSpace(os.Getenv("GDRIVE_OAUTH_TOKEN_URL")); v != "" {
			cfg.TokenURL = v
		}
	}
}

func hasGDriveEnvConfig() bool {
	return strings.TrimSpace(os.Getenv("GDRIVE_OAUTH_CLIENT_FILE")) != "" &&
		strings.TrimSpace(os.Getenv("GDRIVE_OAUTH_TOKEN_FILE")) != ""
}

// LoadGDriveConfigFile reads a single JSON credential file (flat, nested
// installed/web, or referencing separate client/token files) into GDriveConfig.
// Errors never quote file contents.
func LoadGDriveConfigFile(path string) (GDriveConfig, error) {
	raw, err := readBoundedSecretFile(path, "gdrive config")
	if err != nil {
		return GDriveConfig{}, err
	}
	var doc gdriveCredentialDocument
	if err := json.Unmarshal(raw, &doc); err != nil {
		return GDriveConfig{}, errors.New("acquisition: gdrive config is not valid JSON")
	}

	var cfg GDriveConfig
	applyGDriveClientDoc(&cfg, doc)
	cfg.RefreshToken = strings.TrimSpace(doc.RefreshToken)
	cfg.AccessToken = strings.TrimSpace(doc.AccessToken)
	cfg.Expiry = parseGDriveExpiry(doc.Expiry)
	if doc.Token != nil {
		if cfg.RefreshToken == "" {
			cfg.RefreshToken = strings.TrimSpace(doc.Token.RefreshToken)
		}
		if cfg.AccessToken == "" {
			cfg.AccessToken = strings.TrimSpace(doc.Token.AccessToken)
		}
		if cfg.Expiry.IsZero() {
			cfg.Expiry = parseGDriveExpiry(doc.Token.Expiry)
		}
	}
	cfg.RootFolderID = strings.TrimSpace(doc.RootFolderID)
	cfg.APIBase = strings.TrimSpace(doc.APIBase)
	cfg.TokenURL = strings.TrimSpace(doc.TokenURL)

	clientFile := firstNonEmpty(doc.ClientFile, doc.OAuthClientFile)
	tokenFile := firstNonEmpty(doc.TokenFile, doc.OAuthTokenFile)
	if clientFile != "" && (cfg.ClientID == "" || cfg.ClientSecret == "") {
		if err := loadGDriveClientInto(&cfg, clientFile); err != nil {
			return GDriveConfig{}, err
		}
	}
	if tokenFile != "" && cfg.RefreshToken == "" {
		if err := loadGDriveTokenInto(&cfg, tokenFile); err != nil {
			return GDriveConfig{}, err
		}
	}

	applyGDriveEnvOverrides(&cfg)
	cfg = cfg.withDefaults()
	if err := cfg.validate(); err != nil {
		return GDriveConfig{}, err
	}
	return cfg, nil
}

// LoadGDriveConfigFromFiles reads separate OAuth client JSON and token JSON files.
func LoadGDriveConfigFromFiles(clientFile, tokenFile string) (GDriveConfig, error) {
	var cfg GDriveConfig
	if err := loadGDriveClientInto(&cfg, clientFile); err != nil {
		return GDriveConfig{}, err
	}
	if err := loadGDriveTokenInto(&cfg, tokenFile); err != nil {
		return GDriveConfig{}, err
	}
	applyGDriveEnvOverrides(&cfg)
	cfg = cfg.withDefaults()
	if err := cfg.validate(); err != nil {
		return GDriveConfig{}, err
	}
	return cfg, nil
}

// LoadGDriveConfigFromEnv loads Drive OAuth credentials from
// GDRIVE_OAUTH_CLIENT_FILE and GDRIVE_OAUTH_TOKEN_FILE.
func LoadGDriveConfigFromEnv() (GDriveConfig, error) {
	return LoadGDriveConfigFromFiles(os.Getenv("GDRIVE_OAUTH_CLIENT_FILE"), os.Getenv("GDRIVE_OAUTH_TOKEN_FILE"))
}

func loadGDriveClientInto(cfg *GDriveConfig, path string) error {
	raw, err := readBoundedSecretFile(path, "gdrive oauth client")
	if err != nil {
		return err
	}
	var doc gdriveCredentialDocument
	if err := json.Unmarshal(raw, &doc); err != nil {
		return errors.New("acquisition: gdrive oauth client file is not valid JSON")
	}
	applyGDriveClientDoc(cfg, doc)
	return nil
}

func loadGDriveTokenInto(cfg *GDriveConfig, path string) error {
	raw, err := readBoundedSecretFile(path, "gdrive oauth token")
	if err != nil {
		return err
	}
	var doc gdriveCredentialDocument
	if err := json.Unmarshal(raw, &doc); err != nil {
		return errors.New("acquisition: gdrive oauth token file is not valid JSON")
	}
	if rt := strings.TrimSpace(doc.RefreshToken); rt != "" {
		cfg.RefreshToken = rt
	}
	if at := strings.TrimSpace(doc.AccessToken); at != "" {
		cfg.AccessToken = at
	}
	if exp := parseGDriveExpiry(doc.Expiry); !exp.IsZero() {
		cfg.Expiry = exp
	}
	if doc.Token != nil {
		if cfg.RefreshToken == "" {
			cfg.RefreshToken = strings.TrimSpace(doc.Token.RefreshToken)
		}
		if cfg.AccessToken == "" {
			cfg.AccessToken = strings.TrimSpace(doc.Token.AccessToken)
		}
		if cfg.Expiry.IsZero() {
			cfg.Expiry = parseGDriveExpiry(doc.Token.Expiry)
		}
	}
	return nil
}

func firstNonEmpty(values ...string) string {
	for _, v := range values {
		if s := strings.TrimSpace(v); s != "" {
			return s
		}
	}
	return ""
}

type driveInt64 int64

func (d *driveInt64) UnmarshalJSON(data []byte) error {
	s := strings.TrimSpace(string(data))
	if s == "" || s == "null" {
		*d = 0
		return nil
	}
	if len(s) >= 2 && s[0] == '"' && s[len(s)-1] == '"' {
		s = s[1 : len(s)-1]
	}
	if s == "" {
		*d = 0
		return nil
	}
	v, err := strconv.ParseInt(s, 10, 64)
	if err != nil {
		return err
	}
	*d = driveInt64(v)
	return nil
}

type gdriveFileMeta struct {
	ID             string      `json:"id"`
	Name           string      `json:"name"`
	MimeType       string      `json:"mimeType"`
	Size           *driveInt64 `json:"size"`
	MD5Checksum    string      `json:"md5Checksum"`
	ModifiedTime   string      `json:"modifiedTime"`
	HeadRevisionID string      `json:"headRevisionId"`
	Trashed        bool        `json:"trashed"`
}

type gdriveRevisionMeta struct {
	ID           string      `json:"id"`
	Size         *driveInt64 `json:"size"`
	MD5Checksum  string      `json:"md5Checksum"`
	ModifiedTime string      `json:"modifiedTime"`
}

// GDriveClient is a minimal, thread-safe Google Drive API v3 client using stdlib net/http.
type GDriveClient struct {
	cfg            GDriveConfig
	httpClient     *http.Client
	retryBaseDelay time.Duration

	tokenMu     sync.Mutex
	accessToken string
	expiry      time.Time

	cacheMu     sync.RWMutex
	folderCache map[string]string
}

// NewGDriveClient constructs a Google Drive API v3 client from cfg.
func NewGDriveClient(cfg GDriveConfig) (*GDriveClient, error) {
	cfg = cfg.withDefaults()
	if err := cfg.validate(); err != nil {
		return nil, err
	}
	httpClient := cfg.HTTPClient
	if httpClient == nil {
		if t, ok := http.DefaultTransport.(*http.Transport); ok {
			transport := t.Clone()
			transport.ResponseHeaderTimeout = 30 * time.Second
			httpClient = &http.Client{Transport: transport}
		} else {
			httpClient = &http.Client{}
		}
	}
	return &GDriveClient{
		cfg:            cfg,
		httpClient:     httpClient,
		retryBaseDelay: defaultGDriveRetryBaseDelay,
		accessToken:    strings.TrimSpace(cfg.AccessToken),
		expiry:         cfg.Expiry,
		folderCache:    make(map[string]string),
	}, nil
}

// NewGDriveAcquisitionResolver resolves "gdrive://<bucket>/<key>[?versionId=<fileId>:<revId>]"
// directly via Google Drive API v3 and seals the fetched bytes into root.
func NewGDriveAcquisitionResolver(root string, cfg GDriveConfig) (platformpostgres.ImmutableAcquisitionResolver, error) {
	return newGDriveAcquisitionResolver(root, "gdrive", cfg)
}

func newGDriveAcquisitionResolver(root, scheme string, cfg GDriveConfig) (platformpostgres.ImmutableAcquisitionResolver, error) {
	client, err := NewGDriveClient(cfg)
	if err != nil {
		return nil, err
	}
	return newGDriveAcquisitionResolverWithClient(root, scheme, client)
}

func newGDriveAcquisitionResolverWithClient(root, scheme string, client *GDriveClient) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("acquisition: gdrive resolver root is required")
	}
	if client == nil {
		return nil, errors.New("acquisition: gdrive client is required")
	}
	if _, err := prepareSealRoot(root); err != nil {
		return nil, err
	}
	return func(ctx context.Context, ref proffer.Ref) (platformpostgres.ImmutableAcquisition, error) {
		if err := ctx.Err(); err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		bucket, key, err := parseObjectStorageRef(scheme, ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		versionID, err := objectStorageVersion(ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		return resolveGDriveAndSeal(ctx, root, scheme, bucket, key, versionID, client)
	}, nil
}

// newLazyGDriveAcquisitionResolver defers reading the credential file(s) until the
// first acquisition call so a missing or bad secret file never blocks worker boot.
func newLazyGDriveAcquisitionResolver(root, scheme, credPath string) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("acquisition: gdrive resolver root is required")
	}
	if _, err := prepareSealRoot(root); err != nil {
		return nil, err
	}
	var (
		mu     sync.Mutex
		client *GDriveClient
	)
	open := func() (*GDriveClient, error) {
		mu.Lock()
		defer mu.Unlock()
		if client != nil {
			return client, nil
		}
		var (
			cfg GDriveConfig
			err error
		)
		if strings.TrimSpace(credPath) != "" {
			cfg, err = LoadGDriveConfigFile(credPath)
			if err != nil {
				return nil, fmt.Errorf("object store %q: fix the credential file %s: %w", scheme, credPath, err)
			}
		} else {
			cfg, err = LoadGDriveConfigFromEnv()
			if err != nil {
				return nil, fmt.Errorf("object store %q: fix GDRIVE_OAUTH_CLIENT_FILE/GDRIVE_OAUTH_TOKEN_FILE: %w", scheme, err)
			}
		}
		c, err := NewGDriveClient(cfg)
		if err != nil {
			return nil, fmt.Errorf("object store %q: invalid gdrive config: %w", scheme, err)
		}
		client = c
		return client, nil
	}
	return func(ctx context.Context, ref proffer.Ref) (platformpostgres.ImmutableAcquisition, error) {
		if err := ctx.Err(); err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		bucket, key, err := parseObjectStorageRef(scheme, ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		versionID, err := objectStorageVersion(ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		c, err := open()
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		return resolveGDriveAndSeal(ctx, root, scheme, bucket, key, versionID, c)
	}, nil
}

func resolveGDriveAndSeal(ctx context.Context, root, scheme, bucket, key, versionID string, client *GDriveClient) (platformpostgres.ImmutableAcquisition, error) {
	body, expectedSize, err := client.openObject(ctx, key, versionID)
	if err != nil {
		return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: fetch %s object %s/%s: %w", scheme, bucket, key, err)
	}
	defer body.Close()

	sealed, err := sealStream(ctx, root, body)
	if err != nil {
		return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: seal %s object %s/%s: %w", scheme, bucket, key, err)
	}
	if expectedSize >= 0 && expectedSize != sealed.ByteLength {
		return platformpostgres.ImmutableAcquisition{}, fmt.Errorf(
			"acquisition: %s object %s/%s reported %d bytes but %d were sealed",
			scheme, bucket, key, expectedSize, sealed.ByteLength,
		)
	}
	return sealed, nil
}

func parseGDriveVersionID(versionID string) (fileID, revID string, err error) {
	if idx := strings.IndexByte(versionID, ':'); idx >= 0 {
		fileID = versionID[:idx]
		revID = versionID[idx+1:]
		if fileID == "" || revID == "" || strings.ContainsRune(revID, ':') {
			return "", "", errors.New("acquisition: invalid gdrive versionId format; expected <fileId>:<revId>")
		}
	} else {
		fileID = versionID
	}
	if err := validateDriveID(fileID, "fileId"); err != nil {
		return "", "", err
	}
	if revID != "" {
		if err := validateDriveID(revID, "revId"); err != nil {
			return "", "", err
		}
	}
	return fileID, revID, nil
}

func validateDriveID(id, label string) error {
	if id == "" || strings.ContainsAny(id, "/\\\r\n\x00 ") || id == "." || id == ".." {
		return fmt.Errorf("acquisition: invalid gdrive %s", label)
	}
	return nil
}

func splitDriveKey(key string) ([]string, error) {
	trimmed := strings.TrimPrefix(key, "/")
	if trimmed == "" || strings.ContainsAny(trimmed, "\\\r\n\x00") {
		return nil, errors.New("acquisition: invalid gdrive object key")
	}
	segments := strings.Split(trimmed, "/")
	for _, seg := range segments {
		if seg == "" || seg == "." || seg == ".." {
			return nil, errors.New("acquisition: invalid gdrive object key segment")
		}
	}
	return segments, nil
}

// OpenObject opens the media stream for key (and optional versionID formatted as
// <fileId> or <fileId>:<revId>), returning the body and expected byte length (-1 if unknown).
func (c *GDriveClient) OpenObject(ctx context.Context, key, versionID string) (io.ReadCloser, int64, error) {
	return c.openObject(ctx, key, versionID)
}

// OpenObjectRange opens a byte range (e.g. "bytes=0-1023") of key and optional versionID.
func (c *GDriveClient) OpenObjectRange(ctx context.Context, key, versionID, byteRange string) (io.ReadCloser, int64, error) {
	if strings.TrimSpace(byteRange) == "" {
		return c.openObject(ctx, key, versionID)
	}
	return c.openObjectWithRange(ctx, key, versionID, byteRange)
}

func (c *GDriveClient) openObject(ctx context.Context, key, versionID string) (io.ReadCloser, int64, error) {
	return c.openObjectWithRange(ctx, key, versionID, "")
}

func (c *GDriveClient) openObjectWithRange(ctx context.Context, key, versionID, byteRange string) (io.ReadCloser, int64, error) {
	if _, err := splitDriveKey(key); err != nil {
		return nil, -1, err
	}

	var fileID, revID string
	var expectedSize int64 = -1
	var headRevID string

	if versionID != "" {
		var err error
		fileID, revID, err = parseGDriveVersionID(versionID)
		if err != nil {
			return nil, -1, err
		}
		meta, err := c.statFileByID(ctx, fileID)
		if err != nil {
			return nil, -1, err
		}
		if meta.ID != fileID {
			return nil, -1, errors.New("acquisition: google drive returned a different fileId")
		}
		if meta.MimeType == gdriveFolderMimeType {
			return nil, -1, errors.New("acquisition: google drive target is a folder")
		}
		headRevID = meta.HeadRevisionID
		if meta.Size != nil {
			expectedSize = int64(*meta.Size)
		}
		if revID != "" && revID != headRevID {
			revMeta, err := c.statRevision(ctx, fileID, revID)
			if err != nil {
				return nil, -1, err
			}
			if revMeta.ID != revID {
				return nil, -1, errors.New("acquisition: google drive returned a different revision")
			}
			if revMeta.Size != nil {
				expectedSize = int64(*revMeta.Size)
			} else {
				expectedSize = -1
			}
			return c.downloadMedia(ctx, fileID, revID, expectedSize, byteRange)
		}
		if revID != "" && headRevID == "" {
			return nil, -1, errors.New("acquisition: google drive did not confirm headRevisionId")
		}
		return c.downloadMedia(ctx, fileID, revID, expectedSize, byteRange)
	}

	meta, err := c.statPath(ctx, key)
	if err != nil {
		return nil, -1, err
	}
	if meta.Size != nil {
		expectedSize = int64(*meta.Size)
	}
	return c.downloadMedia(ctx, meta.ID, "", expectedSize, byteRange)
}

type limitedReadCloser struct {
	io.Reader
	io.Closer
}

func parseByteRange(byteRange string) (start, end int64, err error) {
	if !strings.HasPrefix(byteRange, "bytes=") {
		return 0, 0, fmt.Errorf("acquisition: unsupported byte range %q", byteRange)
	}
	spec := strings.TrimPrefix(byteRange, "bytes=")
	dash := strings.IndexByte(spec, '-')
	if dash <= 0 || dash == len(spec)-1 {
		return 0, 0, fmt.Errorf("acquisition: invalid byte range %q", byteRange)
	}
	start, err = strconv.ParseInt(spec[:dash], 10, 64)
	if err != nil || start < 0 {
		return 0, 0, fmt.Errorf("acquisition: invalid byte range start %q", byteRange)
	}
	end, err = strconv.ParseInt(spec[dash+1:], 10, 64)
	if err != nil || end < start {
		return 0, 0, fmt.Errorf("acquisition: invalid byte range end %q", byteRange)
	}
	return start, end, nil
}

func (c *GDriveClient) downloadMedia(ctx context.Context, fileID, revID string, expectedSize int64, byteRange string) (io.ReadCloser, int64, error) {
	var endpoint string
	if revID != "" {
		endpoint = fmt.Sprintf("%s/drive/v3/files/%s/revisions/%s?alt=media",
			c.cfg.APIBase, url.PathEscape(fileID), url.PathEscape(revID))
	} else {
		endpoint = fmt.Sprintf("%s/drive/v3/files/%s?alt=media&supportsAllDrives=true",
			c.cfg.APIBase, url.PathEscape(fileID))
	}
	resp, err := c.doAuthRequestWithRange(ctx, http.MethodGet, endpoint, byteRange)
	if err != nil {
		return nil, -1, err
	}
	if byteRange != "" {
		start, end, rangeErr := parseByteRange(byteRange)
		if rangeErr != nil {
			_ = resp.Body.Close()
			return nil, -1, rangeErr
		}
		wantLen := end - start + 1
		switch resp.StatusCode {
		case http.StatusPartialContent:
			if resp.ContentLength >= 0 && resp.ContentLength != wantLen {
				_ = resp.Body.Close()
				return nil, -1, fmt.Errorf("acquisition: google drive range length %d disagrees with Content-Length %d", wantLen, resp.ContentLength)
			}
			return resp.Body, resp.ContentLength, nil
		case http.StatusOK:
			if expectedSize >= 0 && end >= expectedSize {
				_ = resp.Body.Close()
				return nil, -1, fmt.Errorf("acquisition: google drive byte range %s exceeds object size %d", byteRange, expectedSize)
			}
			if _, err := io.CopyN(io.Discard, resp.Body, start); err != nil {
				_ = resp.Body.Close()
				return nil, -1, err
			}
			return &limitedReadCloser{Reader: io.LimitReader(resp.Body, wantLen), Closer: resp.Body}, wantLen, nil
		default:
			apiErr := readDriveAPIError(resp)
			_ = resp.Body.Close()
			return nil, -1, apiErr
		}
	}
	if resp.StatusCode != http.StatusOK {
		apiErr := readDriveAPIError(resp)
		_ = resp.Body.Close()
		return nil, -1, apiErr
	}
	if resp.ContentLength >= 0 {
		if expectedSize >= 0 && resp.ContentLength != expectedSize {
			_ = resp.Body.Close()
			return nil, -1, fmt.Errorf("acquisition: google drive metadata size %d disagrees with Content-Length %d", expectedSize, resp.ContentLength)
		}
		expectedSize = resp.ContentLength
	}
	return resp.Body, expectedSize, nil
}

func (c *GDriveClient) statFileByID(ctx context.Context, fileID string) (gdriveFileMeta, error) {
	endpoint := fmt.Sprintf("%s/drive/v3/files/%s?fields=%s&supportsAllDrives=true",
		c.cfg.APIBase, url.PathEscape(fileID), url.QueryEscape(gdriveFileFields))
	var meta gdriveFileMeta
	if err := c.getJSON(ctx, endpoint, &meta); err != nil {
		return gdriveFileMeta{}, err
	}
	return meta, nil
}

func (c *GDriveClient) statRevision(ctx context.Context, fileID, revID string) (gdriveRevisionMeta, error) {
	endpoint := fmt.Sprintf("%s/drive/v3/files/%s/revisions/%s?fields=%s",
		c.cfg.APIBase, url.PathEscape(fileID), url.PathEscape(revID), url.QueryEscape(gdriveRevisionFields))
	var meta gdriveRevisionMeta
	if err := c.getJSON(ctx, endpoint, &meta); err != nil {
		return gdriveRevisionMeta{}, err
	}
	return meta, nil
}

func (c *GDriveClient) statPath(ctx context.Context, key string) (gdriveFileMeta, error) {
	segments, err := splitDriveKey(key)
	if err != nil {
		return gdriveFileMeta{}, err
	}
	meta, err := c.resolveSegments(ctx, segments)
	if errors.Is(err, errGDriveNotFound) {
		// Invalidate cached parents along this path and retry once in case a cached folder ID went stale.
		c.invalidatePathCache(segments[:len(segments)-1])
		return c.resolveSegments(ctx, segments)
	}
	return meta, err
}

func (c *GDriveClient) resolveSegments(ctx context.Context, segments []string) (gdriveFileMeta, error) {
	parentID := c.cfg.RootFolderID
	for _, folder := range segments[:len(segments)-1] {
		cacheKey := parentID + "\x00" + folder
		c.cacheMu.RLock()
		cachedID, ok := c.folderCache[cacheKey]
		c.cacheMu.RUnlock()
		if ok {
			parentID = cachedID
			continue
		}
		meta, err := c.lookupChild(ctx, parentID, folder, true)
		if err != nil {
			return gdriveFileMeta{}, err
		}
		c.cacheMu.Lock()
		c.folderCache[cacheKey] = meta.ID
		c.cacheMu.Unlock()
		parentID = meta.ID
	}
	return c.lookupChild(ctx, parentID, segments[len(segments)-1], false)
}

func (c *GDriveClient) invalidatePathCache(folders []string) {
	c.cacheMu.Lock()
	defer c.cacheMu.Unlock()
	parentID := c.cfg.RootFolderID
	for _, folder := range folders {
		cacheKey := parentID + "\x00" + folder
		nextID, ok := c.folderCache[cacheKey]
		delete(c.folderCache, cacheKey)
		if !ok {
			return
		}
		parentID = nextID
	}
}

func escapeDriveQueryLiteral(s string) string {
	s = strings.ReplaceAll(s, `\`, `\\`)
	s = strings.ReplaceAll(s, `'`, `\'`)
	return s
}

func (c *GDriveClient) lookupChild(ctx context.Context, parentID, name string, wantFolder bool) (gdriveFileMeta, error) {
	mimeOp := "!="
	if wantFolder {
		mimeOp = "="
	}
	query := fmt.Sprintf(
		"'%s' in parents and name = '%s' and mimeType %s '%s' and trashed = false",
		escapeDriveQueryLiteral(parentID),
		escapeDriveQueryLiteral(name),
		mimeOp,
		gdriveFolderMimeType,
	)
	endpoint := fmt.Sprintf("%s/drive/v3/files?q=%s&fields=%s&supportsAllDrives=true&includeItemsFromAllDrives=true&pageSize=2",
		c.cfg.APIBase,
		url.QueryEscape(query),
		url.QueryEscape("files("+gdriveFileFields+")"),
	)
	var list struct {
		Files []gdriveFileMeta `json:"files"`
	}
	if err := c.getJSON(ctx, endpoint, &list); err != nil {
		return gdriveFileMeta{}, err
	}
	if len(list.Files) == 0 {
		return gdriveFileMeta{}, errGDriveNotFound
	}
	if len(list.Files) > 1 {
		return gdriveFileMeta{}, fmt.Errorf("acquisition: ambiguous google drive entry %q", name)
	}
	return list.Files[0], nil
}

func (c *GDriveClient) getJSON(ctx context.Context, endpoint string, out any) error {
	resp, err := c.doAuthRequest(ctx, http.MethodGet, endpoint)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return readDriveAPIError(resp)
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(out); err != nil {
		return fmt.Errorf("acquisition: decode google drive response: %w", err)
	}
	return nil
}

func (c *GDriveClient) doAuthRequest(ctx context.Context, method, endpoint string) (*http.Response, error) {
	return c.doAuthRequestWithRange(ctx, method, endpoint, "")
}

func (c *GDriveClient) doAuthRequestWithRange(ctx context.Context, method, endpoint, byteRange string) (*http.Response, error) {
	refreshedOn401 := false
	for attempt := 0; attempt <= gdriveMaxRetries; attempt++ {
		token, err := c.getAccessToken(ctx)
		if err != nil {
			return nil, err
		}
		req, err := http.NewRequestWithContext(ctx, method, endpoint, nil)
		if err != nil {
			return nil, err
		}
		req.Header.Set("Authorization", "Bearer "+token)
		if byteRange != "" {
			req.Header.Set("Range", byteRange)
		}

		resp, err := c.httpClient.Do(req)
		if err != nil {
			return nil, err
		}
		if resp.StatusCode == http.StatusUnauthorized && !refreshedOn401 {
			_ = resp.Body.Close()
			refreshedOn401 = true
			if _, err := c.invalidateAndRefreshToken(ctx, token); err != nil {
				return nil, err
			}
			continue
		}
		if (resp.StatusCode == http.StatusTooManyRequests || resp.StatusCode == http.StatusServiceUnavailable) && attempt < gdriveMaxRetries {
			delay := retryDelay(resp.Header.Get("Retry-After"), c.retryBaseDelay, attempt)
			_ = resp.Body.Close()
			if err := sleepWithContext(ctx, delay); err != nil {
				return nil, err
			}
			continue
		}
		return resp, nil
	}
	return nil, errors.New("acquisition: google drive request exhausted retries")
}

func retryDelay(retryAfter string, base time.Duration, attempt int) time.Duration {
	if secs, err := strconv.Atoi(strings.TrimSpace(retryAfter)); err == nil && secs > 0 {
		d := time.Duration(secs) * time.Second
		if d > 10*time.Second {
			return 10 * time.Second
		}
		return d
	}
	return base << attempt
}

func sleepWithContext(ctx context.Context, d time.Duration) error {
	if d <= 0 {
		return nil
	}
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}

func readDriveAPIError(resp *http.Response) error {
	if resp.StatusCode == http.StatusNotFound {
		return errGDriveNotFound
	}
	snippet, _ := io.ReadAll(io.LimitReader(resp.Body, 2048))
	msg := strings.TrimSpace(string(snippet))
	if msg == "" {
		return fmt.Errorf("acquisition: google drive HTTP %d", resp.StatusCode)
	}
	return fmt.Errorf("acquisition: google drive HTTP %d: %s", resp.StatusCode, msg)
}

func (c *GDriveClient) getAccessToken(ctx context.Context) (string, error) {
	c.tokenMu.Lock()
	defer c.tokenMu.Unlock()
	if c.accessToken != "" && time.Now().Add(gdriveTokenExpirySkew).Before(c.expiry) {
		return c.accessToken, nil
	}
	return c.refreshTokenLocked(ctx)
}

func (c *GDriveClient) invalidateAndRefreshToken(ctx context.Context, failedToken string) (string, error) {
	c.tokenMu.Lock()
	defer c.tokenMu.Unlock()
	if c.accessToken != "" && c.accessToken != failedToken && time.Now().Add(gdriveTokenExpirySkew).Before(c.expiry) {
		return c.accessToken, nil
	}
	return c.refreshTokenLocked(ctx)
}

func (c *GDriveClient) refreshTokenLocked(ctx context.Context) (string, error) {
	form := url.Values{
		"client_id":     {c.cfg.ClientID},
		"client_secret": {c.cfg.ClientSecret},
		"refresh_token": {c.cfg.RefreshToken},
		"grant_type":    {"refresh_token"},
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.cfg.TokenURL, strings.NewReader(form.Encode()))
	if err != nil {
		return "", fmt.Errorf("acquisition: build oauth token request: %w", err)
	}
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return "", fmt.Errorf("acquisition: oauth token exchange: %w", err)
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(io.LimitReader(resp.Body, 64<<10))
	if err != nil {
		return "", fmt.Errorf("acquisition: read oauth token response: %w", err)
	}
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("acquisition: oauth token exchange returned HTTP %d", resp.StatusCode)
	}
	var parsed struct {
		AccessToken string `json:"access_token"`
		ExpiresIn   int64  `json:"expires_in"`
	}
	if err := json.Unmarshal(body, &parsed); err != nil {
		return "", errors.New("acquisition: oauth token response is not valid JSON")
	}
	if strings.TrimSpace(parsed.AccessToken) == "" {
		return "", errors.New("acquisition: oauth token response missing access_token")
	}
	ttl := time.Duration(parsed.ExpiresIn) * time.Second
	if ttl <= 0 {
		ttl = time.Hour
	}
	c.accessToken = parsed.AccessToken
	c.expiry = time.Now().Add(ttl)
	return c.accessToken, nil
}
