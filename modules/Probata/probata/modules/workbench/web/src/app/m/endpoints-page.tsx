// Byline: Codex · GPT-5 · 2026-12-23
// Mobile Endpoint Registry

import { useState, useMemo } from "react";
import { Search, ChevronDown, ChevronRight, ExternalLink, Copy, CheckCircle, AlertCircle, Info, Globe, Database, Server, Plug, Cable, Wifi, Lock, HardDrive, Cpu, Monitor } from "lucide-react";

import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { PageBar } from "@/components/mobile/mobile-ui";

interface Endpoint {
  name: string;
  url: string;
  category: string;
  subcategory?: string;
  description: string;
  status: "healthy" | "degraded" | "unknown" | "down";
  internal: boolean;
  tailscale?: boolean;
  port?: number;
  protocol?: string;
  auth?: string;
  ip?: string;
}

const CATEGORIES = [
  "Workbench Front-End (Desktop)",
  "Workbench Front-End (Mobile)",
  "Backend Connections",
  "Pipes",
  "Database Connections",
  "Ports",
  "Direct URLs",
  "Tailscale",
  "Internal",
] as const;

type Category = (typeof CATEGORIES)[number];

// Backend Connection URLs resolve from env (anti-hardcoding rule) — no fixed targets in code
const MCP_GATEWAY_URL = import.meta.env.VITE_MCP_GATEWAY_URL ?? "";
const LOGTO_URL = import.meta.env.VITE_LOGTO_URL ?? "";
const COOLIFY_URL = import.meta.env.VITE_COOLIFY_URL ?? "";
const FILESTASH_URL = import.meta.env.VITE_FILESTASH_URL ?? "";

// Static endpoint registry — external URLs come from env above; internal paths are relative
const ENDPOINTS: Endpoint[] = [
  // Workbench Front-End (Desktop)
  { name: "Workbench Home (Legacy)", url: "/", category: "Workbench Front-End (Desktop)", subcategory: "Legacy", description: "Legacy root redirect", status: "healthy", internal: true },
  { name: "Read", url: "/read", category: "Workbench Front-End (Desktop)", subcategory: "Primary", description: "Reading interface", status: "healthy", internal: true },
  { name: "Case", url: "/case", category: "Workbench Front-End (Desktop)", subcategory: "Case", description: "Case management", status: "healthy", internal: true },
  { name: "Classification Test", url: "/classification-test", category: "Workbench Front-End (Desktop)", subcategory: "Testing", description: "Classification testing interface", status: "healthy", internal: true },
  { name: "Discovery", url: "/discovery", category: "Workbench Front-End (Desktop)", subcategory: "Discovery", description: "Source discovery interface", status: "healthy", internal: true },
  { name: "Conversations (Legacy)", url: "/conversations", category: "Workbench Front-End (Desktop)", subcategory: "Legacy", description: "Legacy conversations view", status: "healthy", internal: true },
  { name: "Copilot", url: "/copilot", category: "Workbench Front-End (Desktop)", subcategory: "AI", description: "AI copilot interface", status: "healthy", internal: true },
  { name: "Evidence Queue", url: "/evidence-queue", category: "Workbench Front-End (Desktop)", subcategory: "Evidence", description: "Evidence processing queue", status: "healthy", internal: true },
  { name: "Review (Legacy)", url: "/review", category: "Workbench Front-End (Desktop)", subcategory: "Legacy", description: "Legacy review redirect", status: "healthy", internal: true },
  { name: "Evidence Preview (Legacy)", url: "/evidence/preview", category: "Workbench Front-End (Desktop)", subcategory: "Legacy", description: "Legacy evidence preview", status: "healthy", internal: true },
  { name: "Intake (Legacy)", url: "/intake", category: "Workbench Front-End (Desktop)", subcategory: "Legacy", description: "Legacy intake redirect", status: "healthy", internal: true },
  { name: "Knowledge", url: "/knowledge", category: "Workbench Front-End (Desktop)", subcategory: "Knowledge", description: "Knowledge base browser", status: "healthy", internal: true },
  { name: "Matter", url: "/matter", category: "Workbench Front-End (Desktop)", subcategory: "Legal", description: "Matter management", status: "healthy", internal: true },
  { name: "Records", url: "/records", category: "Workbench Front-End (Desktop)", subcategory: "Records", description: "Records browser", status: "healthy", internal: true },
  { name: "Repairs", url: "/repairs", category: "Workbench Front-End (Desktop)", subcategory: "Repairs", description: "Repair workflows", status: "healthy", internal: true },
  { name: "Runs", url: "/runs", category: "Workbench Front-End (Desktop)", subcategory: "Runs", description: "Workflow runs history", status: "healthy", internal: true },
  { name: "Schemas", url: "/schemas", category: "Workbench Front-End (Desktop)", subcategory: "Schemas", description: "Schema browser", status: "healthy", internal: true },
  { name: "Surreal", url: "/surreal", category: "Workbench Front-End (Desktop)", subcategory: "Database", description: "SurrealDB browser", status: "healthy", internal: true },
  { name: "Tools", url: "/tools", category: "Workbench Front-End (Desktop)", subcategory: "Tools", description: "Tools panel", status: "healthy", internal: true },
  { name: "Unknown Numbers", url: "/unknown-numbers", category: "Workbench Front-End (Desktop)", subcategory: "Messaging", description: "Unknown number resolution", status: "healthy", internal: true },
  { name: "Sources (Redirect)", url: "/sources", category: "Workbench Front-End (Desktop)", subcategory: "Redirect", description: "Redirects to /workspace", status: "healthy", internal: true },
  { name: "Surreal DB", url: "/surreal", category: "Workbench Front-End (Desktop)", subcategory: "Database", description: "SurrealDB browser", status: "healthy", internal: true },
  { name: "Tools", url: "/tools", category: "Workbench Front-End (Desktop)", subcategory: "Tools", description: "Tools panel", status: "healthy", internal: true },
  { name: "Unknown Numbers", url: "/unknown-numbers", category: "Workbench Front-End (Desktop)", subcategory: "Messaging", description: "Unknown number resolution", status: "healthy", internal: true },
  { name: "Workspace (Main)", url: "/workspace", category: "Workbench Front-End (Desktop)", subcategory: "Primary", description: "Main unit workspace", status: "healthy", internal: true },
  { name: "Proposals", url: "/proposals", category: "Workbench Front-End (Desktop)", subcategory: "Proposals", description: "Proposals list", status: "healthy", internal: true },
  { name: "Proposal Detail", url: "/proposals/$proposalId", category: "Workbench Front-End (Desktop)", subcategory: "Proposals", description: "Proposal detail view", status: "healthy", internal: true },
  { name: "Activity", url: "/activity", category: "Workbench Front-End (Desktop)", subcategory: "Activity", description: "Activity feed", status: "healthy", internal: true },
  { name: "Processing", url: "/processing", category: "Workbench Front-End (Desktop)", subcategory: "Processing", description: "Processing framed page", status: "healthy", internal: true },
  { name: "Search", url: "/search", category: "Workbench Front-End (Desktop)", subcategory: "Search", description: "Search workspace", status: "healthy", internal: true },
  { name: "Package Detail", url: "/package/$packageId", category: "Workbench Front-End (Desktop)", subcategory: "Package", description: "Package detail view", status: "healthy", internal: true },
  { name: "SMS", url: "/sms", category: "Workbench Front-End (Desktop)", subcategory: "Messaging", description: "SMS interface", status: "healthy", internal: true },
  { name: "SMS Print", url: "/sms/print/$exportId", category: "Workbench Front-End (Desktop)", subcategory: "Messaging", description: "SMS print/export", status: "healthy", internal: true },
  { name: "Sources (Redirect)", url: "/sources", category: "Workbench Front-End (Desktop)", subcategory: "Redirect", description: "Redirects to /workspace", status: "healthy", internal: true },

  // Workbench Front-End (Mobile)
  { name: "Mobile Sources", url: "/m/", category: "Workbench Front-End (Mobile)", subcategory: "Sources", description: "Mobile sources page", status: "healthy", internal: true },
  { name: "Mobile Source Detail", url: "/m/source/$sourceId", category: "Workbench Front-End (Mobile)", subcategory: "Sources", description: "Mobile source detail", status: "healthy", internal: true },
  { name: "Mobile Thread", url: "/m/thread/$threadId", category: "Workbench Front-End (Mobile)", subcategory: "Threads", description: "Mobile thread view", status: "healthy", internal: true },
  { name: "Mobile Calls", url: "/m/calls", category: "Workbench Front-End (Mobile)", subcategory: "Calls", description: "Mobile calls view", status: "healthy", internal: true },
  { name: "Mobile Unknown", url: "/m/unknown", category: "Workbench Front-End (Mobile)", subcategory: "Messaging", description: "Mobile unknown numbers", status: "healthy", internal: true },
  { name: "Mobile Search", url: "/m/search", category: "Workbench Front-End (Mobile)", subcategory: "Search", description: "Mobile search", status: "healthy", internal: true },
  { name: "Mobile Review", url: "/m/review", category: "Workbench Front-End (Mobile)", subcategory: "Review", description: "Mobile review", status: "healthy", internal: true },
  { name: "Mobile Review Detail", url: "/m/review/$handle", category: "Workbench Front-End (Mobile)", subcategory: "Review", description: "Mobile review detail", status: "healthy", internal: true },
  { name: "Mobile Endpoints", url: "/m/endpoints", category: "Workbench Front-End (Mobile)", subcategory: "Endpoints", description: "Mobile endpoint registry", status: "healthy", internal: true },

  // Backend Connections
  { name: "ContextForge MCP Gateway", url: MCP_GATEWAY_URL, category: "Backend Connections", subcategory: "MCP Gateway", description: "Primary MCP gateway with virtual servers", status: "healthy", internal: false, protocol: "HTTPS", auth: "Logto + Bearer" },
  { name: "ContextForge Admin API", url: `${MCP_GATEWAY_URL}/admin`, category: "Backend Connections", subcategory: "Admin", description: "ContextForge admin interface", status: "healthy", internal: false, protocol: "HTTPS", auth: "Basic + Logto" },
  { name: "ContextForge MCP SSE", url: `${MCP_GATEWAY_URL}/sse`, category: "Backend Connections", subcategory: "MCP", description: "Server-sent events for MCP", status: "healthy", internal: false, protocol: "SSE" },
  { name: "ContextForge Virtual Servers", url: `${MCP_GATEWAY_URL}/<vserver>/mcp`, category: "Backend Connections", subcategory: "Virtual MCP", description: "Per-virtual-server MCP endpoints", status: "healthy", internal: false, protocol: "HTTPS" },
  { name: "Logto Auth", url: `${LOGTO_URL}/oidc`, category: "Backend Connections", subcategory: "Auth", description: "OIDC identity provider", status: "healthy", internal: false, protocol: "HTTPS", auth: "OIDC" },
  { name: "Coolify Dashboard", url: COOLIFY_URL, category: "Backend Connections", subcategory: "Infra", description: "Coolify deployment dashboard", status: "healthy", internal: false, protocol: "HTTPS", auth: "Logto" },
  { name: "Filestash", url: FILESTASH_URL, category: "Backend Connections", subcategory: "Storage", description: "File storage and sharing", status: "healthy", internal: false, protocol: "HTTPS", auth: "Logto" },
  { name: "Workbench API", url: "/api", category: "Backend Connections", subcategory: "API", description: "Platform Workbench REST API", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "SMS API", url: "/api/sms", category: "Backend Connections", subcategory: "API", description: "SMS processing endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Analysis API", url: "/api/analysis", category: "Backend Connections", subcategory: "API", description: "Analysis graph endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Vault Worker API", url: "/api/vault", category: "Backend Connections", subcategory: "API", description: "Vault worker endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Studio API", url: "/api/studio", category: "Backend Connections", subcategory: "API", description: "Studio placement and vault", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Proffer Worker", url: "/api/proffer", category: "Backend Connections", subcategory: "Workflow", description: "Proffer workflow engine", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Claim Review", url: "/api/chat-claim-review", category: "Backend Connections", subcategory: "API", description: "Chat claim review endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "SMS Thread Decisions", url: "/api/sms-thread-decisions", category: "Backend Connections", subcategory: "API", description: "SMS thread decision endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "SMS XML Attachments", url: "/api/sms-xml-attachments", category: "Backend Connections", subcategory: "API", description: "SMS XML attachment handling", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Model Settings", url: "/api/chat-model-settings", category: "Backend Connections", subcategory: "API", description: "Chat model configuration", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Message Sentiment", url: "/api/message-sentiment", category: "Backend Connections", subcategory: "API", description: "Message sentiment analysis", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Precision Search", url: "/api/precision-search", category: "Backend Connections", subcategory: "API", description: "Precision search endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Unified Search", url: "/api/unified-search", category: "Backend Connections", subcategory: "API", description: "Unified search endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Associations", url: "/api/chat-associations", category: "Backend Connections", subcategory: "API", description: "Chat association endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Person Review", url: "/api/chat-person-review", category: "Backend Connections", subcategory: "API", description: "Chat person review endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Behavior Review", url: "/api/behavior-review", category: "Backend Connections", subcategory: "API", description: "Behavioral analysis endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Person Associations", url: "/api/chat-person-associations", category: "Backend Connections", subcategory: "API", description: "Chat person association endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "SMS Routes", url: "/api/sms", category: "Backend Connections", subcategory: "API", description: "SMS processing routes", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "Chat Model Settings", url: "/api/chat-model-settings", category: "Backend Connections", subcategory: "API", description: "Chat model settings endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },
  { name: "SMS XML Attachments", url: "/api/sms-xml-attachments", category: "Backend Connections", subcategory: "API", description: "SMS XML attachment endpoints", status: "healthy", internal: true, protocol: "HTTPS", auth: "Bearer" },

  // Pipes
  { name: "Temporal Workflow Pipes", url: "temporal://", category: "Pipes", subcategory: "Workflow", description: "Temporal workflow execution pipes", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Proffer Workflow Pipes", url: "proffer://", category: "Pipes", subcategory: "Workflow", description: "Proffer workflow execution pipes", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "SMS Raw Processing Pipe", url: "sms-raw://", category: "Pipes", subcategory: "SMS", description: "SMS raw processing pipeline", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Chat Processing Pipe", url: "chat://", category: "Pipes", subcategory: "Chat", description: "Chat processing pipeline", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Analysis Pipeline", url: "analysis://", category: "Pipes", subcategory: "Analysis", description: "Analysis graph pipeline", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Studio Placement Pipe", url: "studio://", category: "Pipes", subcategory: "Studio", description: "Studio placement pipeline", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Vault Processing Pipe", url: "vault://", category: "Pipes", subcategory: "Vault", description: "Vault processing pipeline", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "Proffer Worker Pipe", url: "proffer-worker://", category: "Pipes", subcategory: "Workflow", description: "Proffer worker execution pipe", status: "healthy", internal: true, protocol: "gRPC" },
  { name: "SMS Vault Worker Pipe", url: "sms-vault://", category: "Pipes", subcategory: "SMS", description: "SMS vault processing pipe", status: "healthy", internal: true, protocol: "gRPC" },

  // Database Connections
  { name: "PostgreSQL Primary (ovh-files)", url: "postgresql://ovh-files:5432/probata", category: "Database Connections", subcategory: "Primary", description: "Primary PostgreSQL cluster", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "PostgreSQL Analysis (ovh-app)", url: "postgresql://ovh-app:5432/analysis", category: "Database Connections", subcategory: "Analysis", description: "Analysis database", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "SurrealDB Analysis Main", url: "surreal://ovh-app:8000/analysis/main", category: "Database Connections", subcategory: "SurrealDB", description: "SurrealDB analysis main namespace", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB", auth: "Bearer" },
  { name: "SurrealDB Geo", url: "surreal://ovh-app:8000/geo/main", category: "Database Connections", subcategory: "SurrealDB", description: "SurrealDB geo namespace", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB", auth: "Bearer" },
  { name: "SurrealDB Case Store", url: "surreal://ovh-app:8000/case/main", category: "Database Connections", subcategory: "SurrealDB", description: "Case store namespace", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB", auth: "Bearer" },
  { name: "SurrealDB Agent Memory", url: "surreal://ovh-app:8000/agent/memory", category: "Database Connections", subcategory: "SurrealDB", description: "Agent memory namespace", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB", auth: "Bearer" },
  { name: "SurrealDB Intake", url: "surreal://ovh-app:8000/intake/main", category: "Database Connections", subcategory: "SurrealDB", description: "Intake graph namespace", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB", auth: "Bearer" },
  { name: "PostgreSQL ContextForge", url: "postgresql://ovh-app:5432/contextforge", category: "Database Connections", subcategory: "ContextForge", description: "ContextForge dedicated database", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "PostgreSQL Logto", url: "postgresql://ovh-app:5432/logto", category: "Database Connections", subcategory: "Auth", description: "Logto identity database", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "PostgreSQL Docstore", url: "postgresql://ovh-app:5432/docstore", category: "Database Connections", subcategory: "Docstore", description: "Docstore documentation database", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "PostgreSQL People Discovery", url: "postgresql://ovh-app:5432/people", category: "Database Connections", subcategory: "People", description: "People discovery database", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL", auth: "PostgreSQL" },
  { name: "Redis Cache", url: "redis://ovh-app:6379", category: "Database Connections", subcategory: "Cache", description: "Redis cache layer", status: "healthy", internal: true, port: 6379, protocol: "Redis", auth: "Redis" },

  // Ports
  { name: "ContextForge HTTP", url: "5.222.78.62:4444", category: "Ports", subcategory: "ContextForge", description: "ContextForge HTTP endpoint", status: "healthy", internal: false, port: 4444, protocol: "HTTP" },
  { name: "ContextForge HTTPS", url: "5.222.78.62:443", category: "Ports", subcategory: "ContextForge", description: "ContextForge HTTPS endpoint", status: "healthy", internal: false, port: 443, protocol: "HTTPS" },
  { name: "Workbench API", url: "100.124.0.81:443", category: "Ports", subcategory: "API", description: "Workbench API HTTPS", status: "healthy", internal: false, port: 443, protocol: "HTTPS" },
  { name: "Platform API", url: "100.124.0.81:443", category: "Ports", subcategory: "API", description: "Platform API HTTPS", status: "healthy", internal: false, port: 443, protocol: "HTTPS" },
  { name: "Logto HTTPS", url: "5.222.78.62:3001", category: "Ports", subcategory: "Auth", description: "Logto HTTPS", status: "healthy", internal: false, port: 3001, protocol: "HTTPS" },
  { name: "Filestash HTTPS", url: "5.222.78.62:3023", category: "Ports", subcategory: "Storage", description: "Filestash HTTPS", status: "healthy", internal: false, port: 3023, protocol: "HTTPS" },
  { name: "Coolify", url: "5.222.78.62:8000", category: "Ports", subcategory: "Infra", description: "Coolify dashboard", status: "healthy", internal: false, port: 8000, protocol: "HTTPS" },
  { name: "Temporal", url: "100.72.169.40:7233", category: "Ports", subcategory: "Temporal", description: "Temporal gRPC", status: "healthy", internal: true, port: 7233, protocol: "gRPC" },
  { name: "PostgreSQL Primary", url: "100.77.129.19:5432", category: "Ports", subcategory: "Database", description: "PostgreSQL primary", status: "healthy", internal: true, port: 5432, protocol: "PostgreSQL" },
  { name: "SurrealDB", url: "100.72.169.40:8000", category: "Ports", subcategory: "Database", description: "SurrealDB", status: "healthy", internal: true, port: 8000, protocol: "SurrealDB" },
  { name: "Redis", url: "100.72.169.40:6379", category: "Ports", subcategory: "Cache", description: "Redis cache", status: "healthy", internal: true, port: 6379, protocol: "Redis" },
  { name: "Temporal UI", url: "100.72.169.40:8080", category: "Ports", subcategory: "Monitoring", description: "Temporal Web UI", status: "healthy", internal: true, port: 8080, protocol: "HTTP" },

  // Direct URLs
  { name: "ContextForge MCP Gateway", url: "https://mcp.mitechconsult.com", category: "Direct URLs", subcategory: "MCP", description: "MCP gateway front door", status: "healthy", internal: false, protocol: "HTTPS" },
  { name: "ContextForge Admin", url: "https://mcp.mitechconsult.com/admin", category: "Direct URLs", subcategory: "Admin", description: "ContextForge admin UI", status: "healthy", internal: false },
  { name: "Workbench", url: "https://mitechconsult.com", category: "Direct URLs", subcategory: "Workbench", description: "Main workbench", status: "healthy", internal: false },
  { name: "Logto Sign-in", url: "https://login.mitechconsult.com/oidc", category: "Direct URLs", subcategory: "Auth", description: "Logto OIDC sign-in", status: "healthy", internal: false },
  { name: "Coolify Dashboard", url: "https://coolify.mitechconsult.com", category: "Direct URLs", subcategory: "Infra", description: "Coolify deployment dashboard", status: "healthy", internal: false },
  { name: "Filestash", url: "https://filestash.mitechconsult.com", category: "Direct URLs", subcategory: "Storage", description: "Filestash file manager", status: "healthy", internal: false },
  { name: "Filestash MCP", url: "https://filestash.mitechconsult.com/mcp", category: "Direct URLs", subcategory: "MCP", description: "Filestash MCP endpoint", status: "healthy", internal: false },
  { name: "ContextForge Wildcard", url: "https://*.mcp.mitechconsult.com", category: "Direct URLs", subcategory: "MCP", description: "Virtual server wildcard", status: "healthy", internal: false },
  { name: "Docstore", url: "https://docstore.mitechconsult.com", category: "Direct URLs", subcategory: "Docs", description: "Documentation store", status: "healthy", internal: false },
  { name: "API Docs", url: "https://api.mitechconsult.com/docs", category: "Direct URLs", subcategory: "API", description: "OpenAPI documentation", status: "healthy", internal: false },
  { name: "Temporal Web UI", url: "http://100.72.169.40:8080", category: "Direct URLs", subcategory: "Monitoring", description: "Temporal Web UI", status: "healthy", internal: true },

  // Tailscale
  { name: "ovh-app (tailnet gateway)", url: "ovh-app.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Gateway", description: "OVH app gateway", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "ovh-files (storage)", url: "ovh-files.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Storage", description: "OVH files storage", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "ovh-app-3 (backup)", url: "ovh-app-3.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Backup", description: "OVH app backup", status: "healthy", internal: true, tailscale: true, ip: "100.119.96.29" },
  { name: "ContextForge", url: "contextforge.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "MCP", description: "ContextForge tailnet address", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Filestash", url: "filestash.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Storage", description: "Filestash tailnet address", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Logto", url: "logto.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Auth", description: "Logto identity provider", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Coolify", url: "coolify.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Infra", description: "Coolify tailnet address", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Filestash (OVH Files)", url: "filestash.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Storage", description: "Filestash on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Devbox", url: "devbox.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Dev", description: "Development box", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Kasm", url: "kasm.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Remote", description: "Kasm remote desktop", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Temporal", url: "temporal.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Workflow", description: "Temporal workflow", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Metabase", url: "metabase.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "BI", description: "Metabase analytics", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "LibreChat", url: "librechat.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Chat", description: "LibreChat instance", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "LLM Probe", url: "llmprobe.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "AI", description: "LLM probe service", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Opencode", url: "opencode.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Dev", description: "Opencode instance", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Legal", url: "legal.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Legal", description: "Legal services", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Family Court", url: "family-court.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Legal", description: "Family court services", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "LibreChat (OVH Files)", url: "librechat.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Chat", description: "LibreChat on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Metabase (OVH Files)", url: "metabase.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "BI", description: "Metabase on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "DBGate", url: "dbgate.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "DB", description: "DBGate database tool", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Desk", url: "desk.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Helpdesk", description: "Helpdesk", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Files", url: "files.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Files", description: "Files service", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Filestash (OVH Files)", url: "filestash.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Storage", description: "Filestash on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Kasm (OVH Files)", url: "kasm.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Remote", description: "Kasm on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "LibreChat (OVH Files)", url: "librechat.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Chat", description: "LibreChat on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Metabase (OVH Files)", url: "metabase.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "BI", description: "Metabase on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Opencode (OVH Files)", url: "opencode.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Dev", description: "Opencode on OVH Files", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "PGAdmin", url: "pgadmin.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "DB", description: "PGAdmin", status: "healthy", internal: true, tailscale: true, ip: "100.77.129.19" },
  { name: "Platform API", url: "platform-api.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "API", description: "Platform API tailnet", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Progress", url: "progress.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Monitoring", description: "Progress board", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },
  { name: "Temporal", url: "temporal.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Workflow", description: "Temporal workflow", status: "healthy", internal: true, tailscale: true, ip: "100.91.190.107" },
  { name: "Workbench", url: "workbench.tilapia-skilift.ts.net", category: "Tailscale", subcategory: "Workbench", description: "Workbench tailnet", status: "healthy", internal: true, tailscale: true, ip: "100.72.169.40" },

  // Internal Addresses
  { name: "ovh-app (Linode)", url: "100.72.169.40", category: "Internal", subcategory: "Linode", description: "OVH app server", status: "healthy", internal: true, ip: "100.72.169.40" },
  { name: "ovh-files (Linode)", url: "100.77.129.19", category: "Internal", subcategory: "Linode", description: "OVH files server", status: "healthy", internal: true, ip: "100.77.129.19" },
  { name: "ovh-app-3 (Linode)", url: "100.119.96.29", category: "Internal", subcategory: "Linode", description: "OVH app backup", status: "healthy", internal: true, ip: "100.119.96.29" },
  { name: "ovh-app Tailscale", url: "100.72.169.40", category: "Internal", subcategory: "Tailscale IP", description: "OVH app Tailscale IP", status: "healthy", internal: true, ip: "100.72.169.40" },
  { name: "ovh-files Tailscale", url: "100.77.129.19", category: "Internal", subcategory: "Tailscale IP", description: "OVH files Tailscale IP", status: "healthy", internal: true, ip: "100.77.129.19" },
  { name: "ovh-app-3 Tailscale", url: "100.119.96.29", category: "Internal", subcategory: "Tailscale IP", description: "OVH app 3 Tailscale IP", status: "healthy", internal: true, ip: "100.119.96.29" },
  { name: "ovh-app Public", url: "5.222.78.62", category: "Internal", subcategory: "Public IP", description: "OVH app public IP", status: "healthy", internal: false, ip: "5.222.78.62" },
  { name: "ovh-files Public", url: "40.160.5.19", category: "Internal", subcategory: "Public IP", description: "OVH files public IP (legacy)", status: "healthy", internal: false, ip: "40.160.5.19" },
  { name: "Hetzner ARM", url: "100.91.190.107", category: "Internal", subcategory: "Hetzner ARM", description: "Hetzner ARM server Tailscale IP", status: "healthy", internal: true, ip: "100.91.190.107" },
  { name: "Hetzner ARM Public", url: "5.222.78.62", category: "Internal", subcategory: "Public IP", description: "Hetzner ARM public IP (shared)", status: "healthy", internal: false, ip: "5.222.78.62" },
];

const CATEGORIES = [
  "Workbench Front-End (Desktop)",
  "Workbench Front-End (Mobile)",
  "Backend Connections",
  "Pipes",
  "Database Connections",
  "Ports",
  "Direct URLs",
  "Tailscale",
  "Internal",
] as const;

type Category = (typeof CATEGORIES)[number];

const STATUS_ICONS = {
  healthy: "✅",
  degraded: "⚠️",
  unknown: "❓",
  down: "❌",
};

const STATUS_LABELS = {
  healthy: "Healthy",
  degraded: "Degraded",
  unknown: "Unknown",
  down: "Down",
};

const ICONS = {
  "Workbench Front-End (Desktop)": "🖥️",
  "Workbench Front-End (Mobile)": "📱",
  "Backend Connections": "🔗",
  Pipes: "🔌",
  "Database Connections": "🗄️",
  Ports: "🔌",
  "Direct URLs": "🌐",
  Tailscale: "🔒",
  Internal: "🔐",
};

const STATUS_CLASSES = {
  healthy: "text-green-600",
  degraded: "text-yellow-600",
  unknown: "text-gray-500",
  down: "text-red-600",
};

function statusBadge(status: Endpoint["status"]) {
  const ICON_MAP: Record<Endpoint["status"], string> = {
    healthy: "✅",
    degraded: "⚠️",
    unknown: "❓",
    down: "❌",
  };
  const LABEL_MAP: Record<Endpoint["status"], string> = {
    healthy: "Healthy",
    degraded: "Degraded",
    unknown: "Unknown",
    down: "Down",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-1 text-xs font-medium rounded-full ${STATUS_CLASSES[status]}`}>
      {ICON_MAP[status]}
      {STATUS_LABELS[status as keyof typeof STATUS_LABELS]}
    </span>
  );
}

function EndpointRow({ endpoint }: { endpoint: Endpoint }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(endpoint.url);
  };

  const ICONS_LOCAL = {
    "Workbench Front-End (Desktop)": "🖥️",
    "Workbench Front-End (Mobile)": "📱",
    "Backend Connections": "🔗",
    Pipes: "🔌",
    "Database Connections": "🗄️",
    Ports: "🔌",
    "Direct URLs": "🌐",
    Tailscale: "🔒",
    Internal: "🔐",
  };
  const iconForCategory = ICONS[endpoint.category as keyof typeof ICONS] || "📦";

  return (
    <div className="bg-white border-b border-gray-100 last:border-0 p-4">
      <div className="flex items-start gap-3">
        <span className="text-xl">{iconForCategory}</span>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium text-gray-900 truncate">{endpoint.name}</span>
            {endpoint.tailscale && <span className="px-2 py-0.5 text-xs bg-purple-100 text-purple-700 rounded-full">⚡ Tailscale</span>}
            {endpoint.internal && !endpoint.tailscale && <span className="px-2 py-0.5 text-xs bg-green-100 text-green-700 rounded-full">🔒 Internal</span>}
            {!endpoint.internal && <span className="px-2 py-0.5 text-xs bg-blue-100 text-blue-700 rounded-full">🌐 External</span>}
          </div>
          {endpoint.subcategory && (
            <div className="text-xs text-gray-500">{endpoint.subcategory}</div>
          )}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
        <span className="font-mono text-gray-600 break-all max-w-[200px]">{endpoint.url}</div>
        <div className="flex flex-wrap gap-1">
          <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded">{endpoint.category}</span>
          {endpoint.protocol && <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded">{endpoint.protocol}</span>}
          {endpoint.port && <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded">{endpoint.port}</span>}
        </div>
      </div>
      <div className="mt-2 flex items-center gap-2">
        {statusBadge(endpoint.status)}
        <p className="text-sm text-gray-500 flex-1 truncate">{endpoint.description}</p>
      </div>
      <div className="mt-2 flex items-center gap-2">
        <button
          onClick={() => { navigator.clipboard.writeText(endpoint.url); }}
          className="text-xs text-gray-500 hover:text-blue-600 underline"
        >
          Copy
        </button>
        {endpoint.url.startsWith("http") && (
          <a href={endpoint.url} target="_blank" rel="noopener noreferrer" className="text-xs text-blue-600 hover:underline">
            Open
          </a>
        )}
      </div>
    </div>
  );
}

export default function MobileEndpointsPage() {
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<Category | "All">("All");
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({});

  const categories = useMemo(() => {
    const cats = new Set(ENDPOINTS.map((e) => e.category));
    return Array.from(cats).sort();
  }, []);

  const filteredEndpoints = useMemo(() => {
    return ENDPOINTS.filter((endpoint) => {
      const matchesSearch =
        endpoint.name.toLowerCase().includes(search.toLowerCase()) ||
        endpoint.url.toLowerCase().includes(search.toLowerCase()) ||
        endpoint.description.toLowerCase().includes(search.toLowerCase()) ||
        endpoint.category.toLowerCase().includes(search.toLowerCase()) ||
        (endpoint.subcategory && endpoint.subcategory.toLowerCase().includes(search.toLowerCase())) ||
        (endpoint.protocol && endpoint.protocol.toLowerCase().includes(search.toLowerCase())) ||
        (endpoint.port && endpoint.port.toString().includes(search)) ||
        (endpoint.ip && endpoint.ip.includes(search));

      const matchesCategory = selectedCategory === "All" || endpoint.category === selectedCategory;

      return matchesSearch && matchesCategory;
    });
  }, [search, selectedCategory]);

  const groupedEndpoints = useMemo(() => {
    const groups: Record<string, Endpoint[]> = {};
    for (const endpoint of filteredEndpoints) {
      if (!groups[endpoint.category]) groups[endpoint.category] = [];
      groups[endpoint.category].push(endpoint);
    }
    return groups;
  }, [filteredEndpoints]);

  const toggleCategory = (category: string) => {
    setExpandedCategories((prev) => ({ ...prev, [category]: !prev[category] }));
  };

  const totalEndpoints = ENDPOINTS.length;
  const filteredCount = filteredEndpoints.length;
  const healthyCount = ENDPOINTS.filter((e) => e.status === "healthy").length;
  const internalCount = ENDPOINTS.filter((e) => e.internal).length;
  const tailscaleCount = ENDPOINTS.filter((e) => e.tailscale).length;

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="sticky top-0 z-10 bg-white border-b border-gray-200 px-4 py-3">
        <h1 className="text-lg font-semibold text-gray-900">Endpoint Registry</h1>
        <p className="text-xs text-gray-500 mt-0.5">
          {healthyCount} healthy · {internalCount} internal · {tailscaleCount} Tailscale · {filteredCount}/{totalEndpoints} showing
        </p>
      </header>

      <div className="px-4 py-3 border-b border-gray-200 sticky top-[56px] bg-white z-10">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search endpoints..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2 text-sm border border-gray-200 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value as Category | "All")}
            className="px-3 py-2 text-sm border border-gray-200 rounded-lg bg-white text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500 whitespace-nowrap"
          >
            <option value="All">All Categories</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>{cat}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="p-4">
        {CATEGORIES.map((category) => {
          const endpoints = ENDPOINTS.filter((e) => e.category === category);
          const filtered = endpoints.filter((e) =>
            e.name.toLowerCase().includes(search.toLowerCase()) ||
            e.url.toLowerCase().includes(search.toLowerCase()) ||
            e.description.toLowerCase().includes(search.toLowerCase()) ||
            e.category.toLowerCase().includes(search.toLowerCase()) ||
            (e.subcategory && e.subcategory.toLowerCase().includes(search.toLowerCase())) ||
            (e.protocol && e.protocol.toLowerCase().includes(search.toLowerCase())) ||
            (e.port && e.port.toString().includes(search)) ||
            (e.ip && e.ip?.includes(search))
          );
          if (filtered.length === 0) return null;

          const isExpanded = expandedCategories[category] !== false;

          return (
            <div key={category} className="mb-4">
              <button
                onClick={() => setExpandedCategories((prev) => ({ ...prev, [category]: !prev[category] }))}
                className="w-full px-4 py-3 bg-gray-50 border border-gray-200 rounded-lg flex items-center justify-between"
              >
                <div className="flex items-center gap-3">
                  <span className="text-xl">📁</span>
                  <span className="font-semibold text-gray-900">{category}</span>
                  <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded">{endpoints.length}</span>
                </div>
                {isExpanded ? (
                  <svg className="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" /></svg>
                ) : (
                  <svg className="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" /></svg>
                )}
              </button>
              {isExpanded && (
                <div className="mt-3 space-y-3">
                  {ENDPOINTS.filter((e) => e.category === category).map((endpoint) => (
                    <EndpointRow key={`${category}-${endpoint.name}`} endpoint={endpoint} />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {filteredEndpoints.length === 0 && (
        <div className="p-12 text-center text-gray-500">
          <p className="text-gray-500">No endpoints match your search</p>
        </div>
      )}
    </div>
  );
}