package dedicatedelt

import (
	"embed"
	"strings"

	"github.com/Cursedpotential/probata/engine/sourceformat"
)

const (
	FormatGoogleFiRecords      = sourceformat.GoogleFiRecords
	FormatGoogleFiHistory      = sourceformat.GoogleFiHistory
	FormatGooglePhotosComments = sourceformat.GooglePhotosComments
)

//go:embed native_templates/*.sql
var nativeTemplates embed.FS

// NativeRawTemplate returns the one retained SQL source for a structured raw
// format, never a caller-supplied statement. The same bytes export to the
// dedicated server manifest and pin its completion receipt.
func NativeRawTemplate(format string) (string, bool) {
	switch format {
	case FormatGoogleFiRecords, FormatGoogleFiHistory, FormatGooglePhotosComments:
		raw, err := nativeTemplates.ReadFile("native_templates/" + format + ".sql")
		if err != nil {
			panic(err)
		}
		return strings.ReplaceAll(string(raw), "\r\n", "\n"), true
	default:
		return "", false
	}
}

func NativeRawTemplates() map[string]string {
	result := make(map[string]string, 3)
	for _, format := range []string{FormatGoogleFiRecords, FormatGoogleFiHistory, FormatGooglePhotosComments} {
		result[format], _ = NativeRawTemplate(format)
	}
	return result
}
