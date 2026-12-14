package studioread

import (
	"context"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/pelletier/go-toml/v2"
	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

// Listing holds the same hosted workspace and primary home settings as the Platform API's Studio mount.
type Listing struct {
	endpoint  string
	namespace string
	database  string
	auth      surrealdb.Auth
	bucket    string
	homeRoot  string
}

var (
	workspaceIdentifier = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*$`)
	engineSeries        = regexp.MustCompile(`^[34](\.[0-9]+)?$`)
)

// NewListingFromEnvironment resolves configuration and leaves connection setup to Containers.
func NewListingFromEnvironment() (*Listing, error) {
	invalid := func(reason string) (*Listing, error) {
		return nil, &Error{Status: 503, Message: "Container Studio configuration is invalid: " + reason}
	}
	if strings.ToLower(strings.TrimSpace(os.Getenv("CS_DB_MODE"))) != "hosted" {
		return nil, &Error{Status: 503, Message: "Container Studio is not configured in the Platform API: set CS_DB_MODE=hosted, CS_DB_URL, CS_DB_USERNAME, CS_DB_PASSWORD (or CS_DB_PASSWORD_FILE) and CS_SCAN_ROOTS_JSON"}
	}
	var file struct {
		Database struct {
			URL          string `toml:"url"`
			Namespace    string `toml:"namespace"`
			Name         string `toml:"database"`
			AuthLevel    string `toml:"auth_level"`
			EngineSeries any    `toml:"engine_series"`
		} `toml:"database"`
	}
	file.Database.Namespace = "analysis"
	file.Database.Name = "main"
	file.Database.AuthLevel = "database"
	file.Database.EngineSeries = "3"
	if path := firstSetting(os.Getenv("CS_CONFIG"), os.Getenv("CONTAINER_STUDIO_CONFIG")); path != "" {
		if strings.HasPrefix(path, "~/") {
			home, err := os.UserHomeDir()
			if err != nil {
				return invalid("CS_CONFIG home directory could not be resolved")
			}
			path = filepath.Join(home, path[2:])
		}
		body, err := os.ReadFile(path)
		if err != nil {
			return invalid("CS_CONFIG is unreadable")
		}
		if err := toml.Unmarshal(body, &file); err != nil {
			return invalid("CS_CONFIG must contain a valid [database] section")
		}
	}
	endpoint := firstSetting(os.Getenv("CS_DB_URL"), os.Getenv("CONTAINER_STUDIO_DB_URL"), file.Database.URL)
	if endpoint == "" {
		return invalid("Hosted mode requires CS_DB_URL. No implicit server fallback")
	}
	target, err := url.Parse(endpoint)
	if err != nil {
		return invalid("Hosted mode requires a SurrealDB WebSocket or HTTP URL")
	}
	switch target.Scheme {
	case "wss", "https", "ws", "http":
	default:
		return invalid("Hosted mode requires a SurrealDB WebSocket or HTTP URL")
	}
	host := target.Hostname()
	if host == "" || target.Fragment != "" {
		return invalid("Hosted DB URL must include a hostname and no fragment")
	}
	if target.User != nil || target.RawQuery != "" {
		return invalid("Credentials or tokens must not be embedded in the DB URL")
	}
	if (target.Scheme == "ws" || target.Scheme == "http") && host != "127.0.0.1" && host != "localhost" && host != "::1" &&
		!strings.EqualFold(os.Getenv("CS_DB_INSECURE_REMOTE_OK"), "true") {
		return invalid("Remote hosted SurrealDB requires TLS; explicitly opt in for trusted HTTP")
	}
	namespace := firstSetting(os.Getenv("CS_DB_NAMESPACE"), file.Database.Namespace)
	database := firstSetting(os.Getenv("CS_DB_DATABASE"), file.Database.Name)
	if !workspaceIdentifier.MatchString(namespace) || !workspaceIdentifier.MatchString(database) {
		return invalid("SurrealDB namespace and database must use safe identifiers")
	}
	if !engineSeries.MatchString(firstSetting(os.Getenv("CS_DB_ENGINE_SERIES"), fmt.Sprint(file.Database.EngineSeries))) {
		return invalid("CS_DB_ENGINE_SERIES must be 3 or 4, or a minor series such as 3.0 or 4.0")
	}
	auth := surrealdb.Auth{Username: os.Getenv("CS_DB_USERNAME"), Password: os.Getenv("CS_DB_PASSWORD")}
	if path := os.Getenv("CS_DB_PASSWORD_FILE"); auth.Password == "" && path != "" {
		secret, err := os.ReadFile(path)
		if err != nil {
			return invalid("CS_DB_PASSWORD_FILE is unreadable")
		}
		auth.Password = strings.TrimRight(string(secret), "\r\n")
	}
	if (auth.Username == "") != (auth.Password == "") {
		return invalid("Hosted username and password must be supplied together")
	}
	switch strings.ToLower(firstSetting(os.Getenv("CS_DB_AUTH_LEVEL"), file.Database.AuthLevel)) {
	case "database":
		auth.Namespace, auth.Database = namespace, database
	case "namespace":
		auth.Namespace = namespace
	case "root":
	default:
		return invalid("CS_DB_AUTH_LEVEL must be database, namespace or root")
	}
	return &Listing{
		endpoint: target.String(), namespace: namespace, database: database, auth: auth,
		bucket:   strings.TrimSpace(firstSetting(os.Getenv("PROPRIA_PRIMARY_STORAGE_BUCKET"), os.Getenv("CS_SOURCE_BUCKET"), objectstores.DefaultPrimaryBucket)),
		homeRoot: strings.Trim(strings.TrimSpace(firstSetting(os.Getenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX"), objectstores.DefaultPrimaryHomePrefix)), "/"),
	}, nil
}

func firstSetting(values ...string) string {
	for _, value := range values {
		if value != "" {
			return value
		}
	}
	return ""
}

func (l *Listing) open(ctx context.Context) (*surrealdb.DB, error) {
	db, err := surrealdb.FromEndpointURLString(ctx, l.endpoint)
	if err != nil {
		return nil, &Error{Status: 503, Message: "Container Studio workspace connection failed"}
	}
	if l.auth.Username != "" {
		_, err = db.SignIn(ctx, &l.auth)
	}
	if err == nil {
		err = db.Use(ctx, l.namespace, l.database)
	}
	if err != nil {
		closeDB(db)
		return nil, &Error{Status: 503, Message: "Container Studio workspace login failed"}
	}
	return db, nil
}

func closeDB(db *surrealdb.DB) {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	_ = db.Close(ctx)
}
