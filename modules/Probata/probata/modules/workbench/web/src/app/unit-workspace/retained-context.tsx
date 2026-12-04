// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (independent package metadata review).
/** Bind existing workspace card anatomy to adopted, verified context and exact saved works. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, MessageSquare, MessagesSquare } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import {
  readContainerContext,
  recoverConversationWorks,
  retainedReaderHref,
  retainedWorkTextUrl,
  type RetainedConversation,
} from "@/lib/intermediate-client";
import { Pill, StatStrip, SummaryFields, SummaryState, Tabs } from "./workspace-summary";
import type { WorkspaceSection } from "./workspace-state";
import { MetadataDecision } from "@/components/review/metadata-decision";
import { PackageActivity } from "@/components/review/package-activity";

export const RETAINED_CONTEXT_SECTIONS = new Set<WorkspaceSection>([
  "context",
  "metadata",
  "provenance",
  "workflow",
  "claims",
  "timeline",
]);

type RetainedContextProps = {
  containerId: string;
  section: WorkspaceSection;
  params: URLSearchParams;
  expanded?: boolean;
};

/** Mount package reviews independently from the retained-output reader's availability.
 * Inputs: selected cell, section and view state. Output: existing card composition plus P1.
 * Effects: child reads and explicit owner actions; pick for cell-bound workspace cards.
 */
export function RetainedContainerContext(props: RetainedContextProps) {
  if (props.section === "workflow")
    return <PackageActivity containerId={props.containerId} params={props.params} expanded={props.expanded} />;
  return (
    <div className="space-y-4">
      {props.section === "metadata" && <MetadataDecision containerId={props.containerId} expanded={props.expanded} />}
      <RetainedContainerBody {...props} />
    </div>
  );
}

/** Reuse the retained server-state query across cards without hiding independent reviews.
 * Inputs: container/section/view pins. Output: existing retained source fields/readers.
 * Effects: reads and explicit created-work recovery; pick below the package review surface.
 */
function RetainedContainerBody({ containerId, section, params, expanded = false }: RetainedContextProps) {
  const key = ["intermediate", "container-context", containerId];
  const client = useQueryClient();
  const overview = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => readContainerContext(containerId, signal),
    staleTime: 30_000,
    retry: false,
  });
  const [tab, setTab] = useState("conversations");
  const recover = useMutation({
    mutationFn: (conversation: RetainedConversation) =>
      recoverConversationWorks(containerId, overview.data!.membership_revision, conversation),
    onSuccess: () => client.invalidateQueries({ queryKey: key }),
  });
  if (overview.isPending)
    return (
      <SummaryState title="Reading retained context…">Loading the selected cell’s processed packages.</SummaryState>
    );
  if (overview.isError)
    return (
      <SummaryState title="Context unavailable" error>
        {overview.error.message}
      </SummaryState>
    );
  const data = overview.data;
  const generations = data.packages.flatMap((pkg) => pkg.generations);
  const ai = generations.filter((g) => g.source_kind === "ai_conversation");
  const conversations = ai.flatMap((g) => g.conversations);
  const messages = ai.reduce((n, g) => n + g.message_count, 0);
  const publications = data.publications.items;
  const counts = (kind: string) => publications.reduce((n, p) => n + (p.counts[kind] || 0), 0);
  const works = publications.flatMap((p) => p.works.map((work) => ({ ...work, publication: p.publication_id })));
  if (section === "metadata")
    return (
      <div className="pw-summary">
        <SummaryFields
          fields={[
            ["Phase", "Context"],
            ["Membership revision", String(data.membership_revision)],
            ["Adopted packages", String(data.packages.length)],
            ["Retained generations", String(generations.length)],
            ["AI conversations", String(conversations.length)],
            ["Messages", String(messages)],
          ]}
        />
      </div>
    );
  if (section === "provenance")
    return (
      <div className="pw-summary">
        <SummaryFields
          fields={[
            ["Membership", `Current Studio revision ${data.membership_revision}`],
            ["Originals", "Retained in B2"],
            [
              "Context verification",
              generations.length ? `${generations.length} generation count/digest verified` : "No retained generation",
            ],
            ["Created works", `${works.length} saved exact-source revisions`],
          ]}
        />
        {generations.slice(0, expanded ? 20 : 2).map((g) => (
          <p key={g.selection.generation_id} className="pw-summary-description">
            <AppLink href={retainedReaderHref(params, g.selection)}>Open source and original</AppLink>
          </p>
        ))}
        <AppLink
          className="pw-button"
          href={`/workspace?${new URLSearchParams({ container: containerId, view: "context" })}`}
        >
          Open conversations and created works
        </AppLink>
      </div>
    );
  if (section === "claims" || section === "timeline")
    return (
      <div className="pw-summary">
        <SummaryFields
          fields={
            section === "claims"
              ? [
                  ["Source accounts", publications.length ? String(counts("source_account")) : "Not extracted"],
                  ["Atomic claims", publications.length ? String(counts("assertion")) : "Not extracted"],
                ]
              : [["Event candidates", publications.length ? String(counts("event_candidate")) : "Not extracted"]]
          }
        />
        <p className="pw-summary-description">
          {section === "claims"
            ? "Source accounts retain what a message says. Atomic claim extraction has not run."
            : "Event extraction has not run. Conversation posting dates remain source metadata."}
        </p>
        <AppLink
          className="pw-button"
          href={`/workspace?${new URLSearchParams({ container: containerId, view: "context" })}`}
        >
          Open retained context
        </AppLink>
      </div>
    );
  return (
    <div className="pw-summary pw-summary--reader">
      <Tabs
        items={[
          { id: "conversations", label: "Conversations" },
          { id: "works", label: "Created works" },
        ]}
        active={tab}
        onChange={setTab}
        label="Context preview"
      />
      {tab === "conversations" ? (
        <>
          <div className="pw-source-title">
            <h3>
              {conversations.length ? `${conversations.length} AI conversations` : "No retained AI conversations"}
            </h3>
            <Pill>CONTEXT</Pill>
          </div>
          <ul className="pw-container-list" aria-label="Retained AI conversations">
            {conversations.slice(0, expanded ? 5000 : 3).map((conversation) => (
              <li key={`${conversation.selection.generation_id}:${conversation.conversation_id}`}>
                <AppLink
                  href={retainedReaderHref(
                    params,
                    conversation.selection,
                    undefined,
                    conversation.conversation_id,
                    conversation.first_ordinal
                  )}
                >
                  <MessagesSquare size={16} aria-hidden="true" />
                  <span className="pw-container-name">{conversation.title || conversation.conversation_id}</span>
                  <span className="pw-container-meta">{conversation.message_count} messages</span>
                </AppLink>
                {expanded && (
                  <button
                    type="button"
                    className="pw-button"
                    disabled={recover.isPending || conversation.text_count === 0}
                    onClick={() => recover.mutate(conversation)}
                  >
                    {recover.isPending && recover.variables === conversation ? "Recovering…" : "Recover created works"}
                  </button>
                )}
              </li>
            ))}
          </ul>
          {!conversations.length && (
            <p className="pw-summary-description">
              Adopt and process an AI export in Sources to retain its conversation contents.
            </p>
          )}
        </>
      ) : (
        <>
          <div className="pw-source-title">
            <h3>{works.length} saved work revisions</h3>
            <Pill>CONTEXT</Pill>
          </div>
          {works.slice(0, expanded ? 100 : 2).map((work) => (
            <article className="pw-passage" key={`${work.publication}:${work.revision_id}`}>
              <div className="pw-passage-head">
                <strong>{work.title}</strong>
                <span>{work.source.source_role}</span>
              </div>
              <p className={expanded ? undefined : "pw-clamp-2"}>{work.preview}</p>
              <a
                href={retainedWorkTextUrl(containerId, work.publication, work)}
                target="_blank"
                rel="noopener noreferrer"
              >
                Open complete work
              </a>
              {" · "}
              <AppLink
                href={retainedReaderHref(
                  params,
                  work.source.selection,
                  work.source.ordinal,
                  work.source.conversation_id,
                  conversations.find((conversation) => conversation.conversation_id === work.source.conversation_id)
                    ?.first_ordinal
                )}
              >
                Open exact source message
              </AppLink>
            </article>
          ))}
          {!publications.length && (
            <p className="pw-summary-description">
              Open this card and recover created works from a retained conversation.
            </p>
          )}
          {publications.length > 0 && !works.length && (
            <p className="pw-summary-description">
              No created-work span was found in the published windows by the current detector.
            </p>
          )}
          {(data.publications.truncated || publications.some((p) => p.works_truncated)) && (
            <p className="pw-summary-description">
              This list is bounded; additional saved revisions are available in their exact publication.
            </p>
          )}
        </>
      )}
      {recover.isError && (
        <p role="alert" className="pw-summary-description">
          {recover.error.message}
        </p>
      )}
      {recover.isSuccess && (
        <p role="status" className="pw-summary-description">
          Created works and source accounts saved with their exact source links.
        </p>
      )}
      <StatStrip
        label="Retained AI context"
        cells={[
          { icon: MessagesSquare, value: conversations.length, label: "Conversations" },
          { icon: MessageSquare, value: messages, label: "Messages" },
          { icon: FileText, value: works.length, label: "Work revisions" },
        ]}
      />
    </div>
  );
}
