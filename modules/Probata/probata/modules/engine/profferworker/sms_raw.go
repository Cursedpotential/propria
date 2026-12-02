// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 2; moved here from the deleted starter).

package profferworker

import (
	"errors"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/smsraw"
)

// smsRawService builds the SMS raw copy service from the environment, or returns nil when SMSRAW_SURREAL_URL is not set.
// Inputs: SMSRAW_SURREAL_URL, SMSRAW_SURREAL_USER, SMSRAW_SURREAL_PASSWORD, SMSRAW_BUCKET, SMSRAW_SOURCE_PREFIX,
// SMSRAW_OWN_LINES (comma separated), SMSRAW_LINK_SECONDS and the b2 entry of OBJECT_STORES_JSON. Effects: none until called.
func smsRawService() (*smsraw.Service, error) {
	url := strings.TrimSpace(os.Getenv("SMSRAW_SURREAL_URL"))
	if url == "" {
		return nil, nil
	}
	user, pass := os.Getenv("SMSRAW_SURREAL_USER"), os.Getenv("SMSRAW_SURREAL_PASSWORD")
	if user == "" || pass == "" {
		return nil, errors.New("sms raw needs SMSRAW_SURREAL_USER and SMSRAW_SURREAL_PASSWORD")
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
	// A missing or bad SMSRAW_LINK_SECONDS leaves LinkTTL zero: reads and copies work, attachment links answer with the error.
	seconds, _ := strconv.Atoi(strings.TrimSpace(os.Getenv("SMSRAW_LINK_SECONDS")))
	return smsraw.New(smsraw.Config{
		Bucket: os.Getenv("SMSRAW_BUCKET"), SourcePrefix: os.Getenv("SMSRAW_SOURCE_PREFIX"), Own: own,
		Region: cfg.Region, Endpoint: cfg.Endpoint, Surreal: rawcopy.Target{URL: url, User: user, Pass: pass},
		LinkTTL: time.Duration(seconds) * time.Second,
	}, client, s3.NewPresignClient(client))
}

// registerSMSRaw installs the SMS raw copy workflows when the service is configured; otherwise the lane is skipped loudly.
func registerSMSRaw(registrar smsraw.Registrar) {
	svc, err := smsRawService()
	if err != nil {
		skipLane("sms raw copy (SMSRAW_*)", err)
		return
	}
	if svc == nil {
		skipLane("sms raw copy (SMSRAW_*)", errors.New("SMSRAW_SURREAL_URL is not set"))
		return
	}
	smsraw.Register(registrar, smsraw.Activities{Svc: svc})
}
