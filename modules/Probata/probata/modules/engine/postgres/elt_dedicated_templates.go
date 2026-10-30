package postgres

import "github.com/Cursedpotential/probata/engine/activities"

// DedicatedELTTemplates exports the existing queries without changing extraction semantics.
// Inputs: none. Outputs: all retained template variants with source markers. Effects: none;
// choose for dedicated DuckDB deployment generation, never invent another parser implementation.
func DedicatedELTTemplates() (map[string]string, error) {
	formats := []activities.StructuredELTFormat{
		activities.StructuredELTFormatCSV, activities.StructuredELTFormatNDJSON,
		activities.StructuredELTFormatSMSXML, activities.StructuredELTFormatChatGPTJSON,
		activities.StructuredELTFormatClaudeJSON, activities.StructuredELTFormatIMessageText,
		activities.StructuredELTFormatFacebookMessenger, activities.StructuredELTFormatFacebookMessengerHTML,
		activities.StructuredELTFormatGenericHTML, activities.StructuredELTFormatPlainText,
		legacyChatGPTQueryFormat,
	}
	result := make(map[string]string, len(formats))
	for _, format := range formats {
		sql, err := structuredELTQueryFor(format, "__PROPRIA_SOURCE_URL__", "b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/__PROPRIA_FILE__")
		if err != nil {
			return nil, err
		}
		result[string(format)] = sql
	}
	return result, nil
}
