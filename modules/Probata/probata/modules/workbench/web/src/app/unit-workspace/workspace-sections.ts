/** The Workspace's sections: card titles, short rail labels and the rail's order, shared by the Workspace page and the
 * one app frame around Search, Proposals and Processing. Moved out of page.tsx unchanged: Claude Code · Opus 5.5 · 2026-11-23.
 */
import {
  Activity,
  Box,
  Clock3,
  FileText,
  GitBranch,
  Globe,
  Layers3,
  Lightbulb,
  Link2,
  MapPinned,
  MessageCircle,
  MessagesSquare,
  Video,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { WorkspaceSection } from "./workspace-state";

/** `compact` is the short name used on the overview card and in the menu when the full title is long (owner 2026-11-12: "Compact view can just be GPS"). */
export interface WorkspaceCard {
  id: WorkspaceSection;
  title: string;
  compact?: string;
  icon: LucideIcon;
  detail: string;
}
export const sections: WorkspaceCard[] = [
  {
    id: "package",
    title: "Sources",
    icon: Box,
    detail: "Inspect sources, organize membership, and keep physical placement separate.",
  },
  {
    id: "metadata",
    title: "Metadata",
    icon: FileText,
    detail: "Original source fields and shared, attributable annotations.",
  },
  {
    id: "provenance",
    title: "Provenance",
    icon: Link2,
    detail: "Follow original locators, source revisions and retained generations.",
  },
  {
    id: "viewer",
    title: "Messages",
    icon: MessageCircle,
    detail: "Read human communications and attachments in their source context.",
  },
  {
    id: "chat",
    title: "Agent Chat",
    icon: MessagesSquare,
    detail: "Work with an agent, follow its actions, and return to saved conversations.",
  },
  {
    id: "chunks",
    title: "Knowledge Processing",
    icon: Layers3,
    detail: "Keep proposed processing separate from completed chunks, created works and retrieval.",
  },
  {
    id: "timeline",
    title: "Timeline",
    icon: Clock3,
    detail: "Inspect source-linked events, time ranges and unresolved time information.",
  },
  {
    id: "geo",
    title: "GPS Location Data",
    compact: "GPS",
    icon: MapPinned,
    detail: "Inspect recorded points, derived paths, visits and their processing.",
  },
  {
    id: "graph",
    title: "Graph Relationships",
    icon: GitBranch,
    detail: "Explore source-linked entities, assertions and relationships.",
  },
  {
    id: "claims",
    title: "Claims & Knowledge",
    icon: Lightbulb,
    detail: "Develop working assertions, source support, conflicts and open questions.",
  },
  {
    id: "workflow",
    title: "Activity & Workflow",
    icon: Activity,
    detail: "Inspect actual processing runs, results and recoverable failures.",
  },
  {
    id: "media",
    title: "Audio & Video",
    icon: Video,
    detail: "Read recordings alongside generated and corrected transcripts.",
  },
  {
    id: "endpoints",
    title: "Endpoint Registry",
    compact: "Endpoints",
    icon: Globe,
    detail: "Complete inventory of all endpoints, connections, pipes, databases, ports, and internal addresses.",
  },
];
export const documentSection: WorkspaceCard = {
  id: "document",
  title: "Document Reader",
  icon: FileText,
  detail: "Inspect the selected original and retained extraction without changing its source type.",
};
export const contextSection: WorkspaceCard = {
  id: "context",
  title: "Context Reader",
  icon: MessagesSquare,
  detail: "Read AI conversations, created works and reference documents with their origins intact.",
};
export const allSections = [...sections, documentSection, contextSection];
/* The rail keeps the reference's one-line labels; card titles keep the owner-approved full names. */
export const navLabels: Partial<Record<WorkspaceSection, string>> = {
  viewer: "Message tables",
  context: "Context",
  chunks: "Knowledge",
  graph: "Graph",
  claims: "Claims",
  workflow: "Activity",
  media: "Media",
  endpoints: "Endpoints",
};
export const navigationSections = [...sections.slice(0, 4), contextSection, ...sections.slice(4)];

/** Visual groups for the left rail (preserving settled section labels per the Dec 10 delivery plan). */
export const railGroups: Array<{ label: string; ids: (WorkspaceSection | "sms" | "proposals" | "search" | "endpoints")[] }> = [
  { label: "Messages", ids: ["sms", "viewer", "proposals"] },
  { label: "Sources & Readers", ids: ["package", "context", "media"] },
  { label: "Analysis", ids: ["chunks", "timeline", "geo", "graph", "claims", "chat"] },
  { label: "Operations", ids: ["workflow", "search", "endpoints"] },
];
