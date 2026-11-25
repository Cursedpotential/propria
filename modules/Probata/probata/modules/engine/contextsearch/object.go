// Package contextsearch recognises conversations with AI by their source format, so AI chats are routed to the AI
// context lane and never into the human-message pipeline.
//
// The package used to also own the pre-approval search object (its fields, validation, dedup keys and object ids)
// that the engine published to the search collections. That store is dead (owner 2026-11-24; see
// docs/DEAD-PIVOTED.md) and nothing published those objects any more, so the object model was removed 2026-11-25.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-25 (search object model removed; IsAIChatFormat kept)
package contextsearch

import "strings"

// aiChatFormats are the source formats of conversations with AI: the engine's own format ids (handler selection,
// structured ELT templates) and the Case Bible writer's, so one source is routed the same way whichever lane imported
// it.
var aiChatFormats = map[string]bool{
	"chatgpt_official_json": true, "chatgpt_json_array": true, "chatgpt_conversations_json": true,
	"claude_conversations_json": true, "claude_ai_export_json": true, "gemini_activity_json": true, "ai_markdown_transcript": true,
	"ai_generic_json": true, "ai_conversations_json": true, "ai_chat_file": true,
}

// IsAIChatFormat reports whether a source format is a conversation with AI.
func IsAIChatFormat(format string) bool {
	return aiChatFormats[strings.ToLower(strings.TrimSpace(format))]
}
