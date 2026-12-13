# Seafile Pro development and Hetzner MCP delivery

The development package and the [portable ZIP](../tooling/Seafile_Pro_Development.zip) contain eight skills, including [Seafile AI and LiteLLM](../tooling/seafile-pro-development/skills/seafile-pro-ai/references/ai.md). The original local archive was located but could not be read. Extracts use the official upstream manual at revision 837ac5f0a3e1fd8634b3008a99ec1bf60b1cf724, plus the versioned vendor chapters.

The owner selected the existing Hetzner app VPS MCP tool container and ContextForge. Use the established login/access path. Model calls through LiteLLM are outbound, and do not give anonymous users access to the system. Keep one integration, which can support analysis and write operations under the usual account authorization as those adapters are built.

The [runtime entry](../tooling/seafile-pro-runtime/README.md) is an additive entry for the existing persistent-volume configuration. No alternate stack is needed. Live activation is pending. The RW connector returned an internal error and its Logto route returned 404. Local terminal and SSH calls returned no output, so the current Hetzner container and ContextForge registration could not be confirmed or changed.

Tracked in [TASK-327](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-327) and Engram `conv_OwtKu734vpQy9Rq4Ql1_A`.
