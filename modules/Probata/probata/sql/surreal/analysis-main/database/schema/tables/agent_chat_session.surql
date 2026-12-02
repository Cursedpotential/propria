DEFINE TABLE OVERWRITE agent_chat_session TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE agent_chat_session_owner ON agent_chat_session FIELDS owner_uid, updated_at;
