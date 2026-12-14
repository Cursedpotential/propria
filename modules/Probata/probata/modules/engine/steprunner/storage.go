package steprunner

// WithStorage passes the worker's registry and placement settings to storage
// consumers. The credential documents stay on their existing read-only mounts.
func WithStorage(step []EnvBinding) []EnvBinding {
	return append([]EnvBinding{
		{Child: "OBJECT_STORES_JSON"}, {Child: "SOURCE_ROOTS_JSON"},
		{Child: "PROPRIA_PRIMARY_STORAGE_SCHEME"}, {Child: "PROPRIA_PRIMARY_STORAGE_BUCKET"},
		{Child: "PROPRIA_PRIMARY_STORAGE_HOME_PREFIX"}, {Child: "PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES"},
		{Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_NAME"}, {Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT"},
		{Child: "PROPRIA_UPLOAD_STORAGE_SCHEME"}, {Child: "PROPRIA_UPLOAD_STORAGE_BUCKET"},
		{Child: "PROPRIA_UPLOAD_STORAGE_VOLUME_NAME"},
	}, step...)
}
