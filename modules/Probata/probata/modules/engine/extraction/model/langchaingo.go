package model

import (
	"github.com/tmc/langchaingo/llms"
	"github.com/tmc/langchaingo/llms/openai"
)

// NewLangChainModel opens the configured model through the platform's existing
// LiteLLM connection. Callers provide their own per-request model options.
func NewLangChainModel(config Config) (llms.Model, error) {
	if err := config.Validate(); err != nil {
		return nil, err
	}
	return openai.New(openai.WithBaseURL(config.BaseURL), openai.WithModel(config.ModelID), openai.WithToken(config.APIKey))
}
