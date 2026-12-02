// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21)

package main

import (
	"errors"
	"net/http"
	"os"
	"strings"

	"github.com/lowcarbdev/sbv/pkg/rawcopy"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"github.com/Cursedpotential/probata/engine/smsraw"
)

func envFile(name string) (string, error) {
	path := os.Getenv(name)
	if path == "" {
		return "", errors.New(name + " is not set")
	}
	b, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(string(b)), nil
}

// smsRawHandler builds the SMS raw copy routes from the environment, or returns nil when SMSRAW_SURREAL_URL is not set.
// Inputs: SMSRAW_SURREAL_URL, SMSRAW_SURREAL_USER_FILE, SMSRAW_SURREAL_PASSWORD_FILE, SMSRAW_BUCKET, SMSRAW_SOURCE_PREFIX,
// SMSRAW_OWN_LINES (comma separated) and the b2 entry of OBJECT_STORES_JSON. Effects: none until a route is called.
func smsRawHandler() (http.Handler, error) {
	url := strings.TrimSpace(os.Getenv("SMSRAW_SURREAL_URL"))
	if url == "" {
		return nil, nil
	}
	user, err := envFile("SMSRAW_SURREAL_USER_FILE")
	if err != nil {
		return nil, err
	}
	pass, err := envFile("SMSRAW_SURREAL_PASSWORD_FILE")
	if err != nil {
		return nil, err
	}
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		return nil, err
	}
	credPath, ok := stores["b2"]
	if !ok {
		return nil, errors.New("sms raw needs a b2 object store in OBJECT_STORES_JSON")
	}
	cfg, err := acquisition.LoadObjectStorageConfigFile(credPath)
	if err != nil {
		return nil, err
	}
	client, err := acquisition.NewS3Client(cfg)
	if err != nil {
		return nil, err
	}
	var own []string
	for _, line := range strings.Split(os.Getenv("SMSRAW_OWN_LINES"), ",") {
		if line = strings.TrimSpace(line); line != "" {
			own = append(own, line)
		}
	}
	svc, err := smsraw.New(smsraw.Config{
		Bucket: os.Getenv("SMSRAW_BUCKET"), SourcePrefix: os.Getenv("SMSRAW_SOURCE_PREFIX"), Own: own,
		Region: cfg.Region, Endpoint: cfg.Endpoint, Surreal: rawcopy.Target{URL: url, User: user, Pass: pass},
	}, client)
	if err != nil {
		return nil, err
	}
	handler, err := runtimeapi.NewSMSRawHTTPHandler(svc)
	if err != nil {
		return nil, err
	}
	return handler.Routes(), nil
}

// mountSMSRawRoutes adds /reference-import/sms/ beside the existing routes.
func mountSMSRawRoutes(existing, sms http.Handler) (http.Handler, error) {
	if existing == nil || sms == nil {
		return nil, errors.New("sms raw routes require existing and sms handlers")
	}
	mux := http.NewServeMux()
	mux.Handle("/reference-import/sms/", sms)
	mux.Handle("/", existing)
	return mux, nil
}
