package studioproposal

import (
	"context"
	"encoding/json"
	"errors"
	"regexp"

	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/temporal"
)

const (
	// SplitChatExportActivity publishes conversation files for one finalized Studio export package.
	SplitChatExportActivity = "split_chat_export_activity"
	splitChatExportStep     = "split_chat_export_step"

	// RecoverChatWorksActivity publishes native created works for one finalized Studio export package.
	RecoverChatWorksActivity = "recover_chat_works_activity"
	recoverChatWorksStep     = "recover_chat_works_step"
)

var chatExportEnv = []steprunner.EnvBinding{
	{Child: "INTAKE_CONTEXT_BACKEND_URL"},
	{Child: "OBJECT_STORES_JSON"},
	{Child: "PROPRIA_PRIMARY_STORAGE_SCHEME"},
	{Child: "PROPRIA_PRIMARY_STORAGE_BUCKET"},
	{Child: "PROPRIA_PRIMARY_STORAGE_HOME_PREFIX"},
	{Child: "PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES"},
	{Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_NAME"},
	{Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT"},
	{Child: "PROPRIA_UPLOAD_STORAGE_SCHEME"},
	{Child: "PROPRIA_UPLOAD_STORAGE_BUCKET"},
	{Child: "CS_SOURCE_BUCKET"},
	{Child: "SURREAL_ANALYSIS_URL", Parent: "SMSRAW_SURREAL_URL"},
	{Child: "SURREAL_ANALYSIS_NS", Parent: "SMSRAW_SURREAL_NS"},
	{Child: "SURREAL_ANALYSIS_DB", Parent: "SMSRAW_SURREAL_DB"},
	{Child: "SURREAL_ANALYSIS_USER", Parent: "SMSRAW_SURREAL_USER"},
	{Child: "SURREAL_ANALYSIS_PASSWORD", Parent: "SMSRAW_SURREAL_PASSWORD"},
}

var (
	chatPackageID       = regexp.MustCompile(`^pkg_([0-9a-f]{24}|[0-9a-f]{32})$`)
	chatRevision        = regexp.MustCompile(`^[1-9][0-9]{0,18}$`)
	chatPlacementPlanID = regexp.MustCompile(`^placement_[0-9a-f]{32}$`)
)

// SplitChatExportReference checks the three exact Studio reference fields.
func SplitChatExportReference(raw json.RawMessage) (map[string]string, error) {
	var reference map[string]string
	if err := json.Unmarshal(raw, &reference); err != nil || len(reference) != 3 {
		return nil, errors.New("expected exactly package_id, membership_revision and placement_plan_id as strings")
	}
	if !chatPackageID.MatchString(reference["package_id"]) {
		return nil, errors.New("package_id must be a Studio package ID")
	}
	if !chatRevision.MatchString(reference["membership_revision"]) {
		return nil, errors.New("membership_revision must be a positive decimal string of at most 19 digits")
	}
	if !chatPlacementPlanID.MatchString(reference["placement_plan_id"]) {
		return nil, errors.New("placement_plan_id must be a Studio placement plan ID")
	}
	return reference, nil
}

// SplitChatExport invokes the split step with only placement references and returns its publication receipt.
func (a *Activities) SplitChatExport(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.runChatExportStep(ctx, splitChatExportStep, raw)
}

// RecoverChatWorks invokes the native created-work recovery step and returns its publication receipt.
func (a *Activities) RecoverChatWorks(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.runChatExportStep(ctx, recoverChatWorksStep, raw)
}

func (a *Activities) runChatExportStep(ctx context.Context, step string, raw json.RawMessage) (map[string]any, error) {
	reference, err := SplitChatExportReference(raw)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, step, reference)
}
