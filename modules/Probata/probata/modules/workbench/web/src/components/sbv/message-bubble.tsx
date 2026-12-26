// Ported from modules/forks/sbv/frontend/src/components/MessageThread.jsx
// (the per-message <div> block inside the "Unified Message and Call View" render,
// including its sender-label-for-group-conversations rule and incoming/outgoing
// alignment/coloring)
// MIT, Copyright (c) 2025 lowcarbdev
// Adapted: Bootstrap utility classes (`d-flex`, Bootstrap primary/white bubble classes, `card`, …)
// replaced with this app's own Tailwind + shadcn tokens; SBV's `message.type === 2`
// sent/received check replaced with this app's own participant-derived `direction`
// (see use-preview-messages.ts, "self" display name convention); the highlighted/
// deep-linked message ring and audio-full-width special case were carried over.
// Byline: Claude Code · Opus 5 · 2026-09-20
// Byline: Claude Code · Sonnet 5.5 · 2026-10-03 (long bodies fold behind "Show more")
// Byline: ChatGPT · 2026-10-18 (original-media slot, preserving derived previews)
"use client";

import type { ReactNode } from "react";
import { NumberIdentity } from "@/components/identity/number-status";
import { AttachmentPreview } from "@/components/sbv/attachment-preview";
import { BUBBLE_TEXT_LIMIT, CollapsibleText } from "@/components/sbv/collapsible-text";
import type { MessageDisplayRow } from "@/hooks/use-preview-messages";
import type { MatterMode } from "@/lib/shared/types";
import { cn } from "@/lib/utils";

interface MessageBubbleProps {
  row: MessageDisplayRow;
  previewHandle: string;
  mode: MatterMode;
  /** True when this preview has more than two distinct participants overall. */
  showSenderLabel: boolean;
  highlighted?: boolean;
  onOpenAttachment?: (attachmentId: string) => void;
  /** Source-linked original-media renderer supplied by the selected-unit reader. */
  attachmentsContent?: ReactNode;
}

interface MessageBubbleContentProps {
  direction: "in" | "out" | "unknown";
  body: string | null;
  senderLabel?: ReactNode;
  sourceLink?: ReactNode;
  highlighted?: boolean;
  wide?: boolean;
  messageId?: string;
  children?: ReactNode;
  footer: ReactNode;
}

/** Render the SBV bubble, sender label and expandable body for either source or processed messages.
 * Inputs: actual display values, optional attachment content and footer. Output: shared SBV presentation.
 * Effects: local body expansion only. Use for raw previews without inventing processed-message handles.
 */
export function MessageBubbleContent({
  direction,
  body,
  senderLabel,
  sourceLink,
  highlighted,
  wide,
  messageId,
  children,
  footer,
}: MessageBubbleContentProps) {
  const isSent = direction === "out";
  return (
    <div
      className={cn("flex", isSent ? "justify-end" : "justify-start")}
      data-testid="message-bubble"
      data-direction={direction}
      data-message-id={messageId}
    >
      <div className={wide ? "w-[90%]" : "max-w-[90%] sm:max-w-[70%]"}>
        <div
          className={cn(
            "rounded-pw-bubble px-4 py-3 text-pw-text-primary shadow-pw-bubble",
            isSent ? "bg-pw-bubble-sent rounded-tr-pw-bubble-tail" : "bg-pw-bubble-received rounded-tl-pw-bubble-tail",
            highlighted && "ring-1 ring-pw-accent"
          )}
        >
          {senderLabel && <div className="mb-1.5 break-words text-sm font-semibold">{senderLabel}</div>}
          {body && (
            <CollapsibleText
              text={body}
              limit={BUBBLE_TEXT_LIMIT}
              className="whitespace-pre-wrap break-words text-base leading-6"
              toggleClassName="text-pw-text-primary underline"
            />
          )}
          {children}
          {footer}
        </div>
        {sourceLink}
      </div>
    </div>
  );
}

/** Bind processed message rows and real media references to the shared SBV bubble.
 * Inputs: retained row, real preview handle and display mode. Output: message and attachment presentation.
 * Effects: existing attachment previews only; use for processed results with materialized media locators.
 */
export function MessageBubble({
  row,
  previewHandle,
  mode,
  showSenderLabel,
  highlighted,
  onOpenAttachment,
  attachmentsContent,
}: MessageBubbleProps) {
  const { message, direction } = row;
  const isSent = direction === "out";
  return (
    <MessageBubbleContent
      direction={direction}
      body={message.body}
      messageId={message.message_id}
      senderLabel={showSenderLabel && !isSent ? row.senderName : undefined}
      highlighted={highlighted}
      wide={message.attachments.some((item) => item.media_type?.startsWith("audio/"))}
      footer={
        <>
          {!isSent && (
            <div className="mt-1" data-testid="message-bubble-identity">
              <NumberIdentity value={row.senderAddress ?? row.senderName} context="a text message" />
            </div>
          )}
          <div
            className={cn(
              "mt-1 flex items-center gap-1 text-[11px]",
              "text-pw-text-secondary"
            )}
          >
            <time dateTime={message.sent_at ?? undefined}>{row.timeLabel}</time>
            <span className="font-mono opacity-70">
              {message.ordinal === undefined ? "Ordinal unavailable" : `#${message.ordinal}`}
            </span>
            {direction === "unknown" && <span>Direction unavailable</span>}
          </div>
        </>
      }
    >
      {message.attachments.length > 0 && (
        <div className="mt-1.5 space-y-1.5">
          {message.attachments.map((attachment) => (
            <AttachmentPreview
              key={attachment.attachment_id}
              attachment={attachment}
              previewHandle={previewHandle}
              mode={mode}
              onOpen={onOpenAttachment ? () => onOpenAttachment(attachment.attachment_id) : undefined}
            />
          ))}
        </div>
      )}
      {attachmentsContent}
      {message.native_record && row.attachmentCount > 0 && (
        <p className="mt-2 text-xs">
          {row.attachmentCount} native parts · decoded media not materialized. See original attributes and ranges in
          Table view.
        </p>
      )}
    </MessageBubbleContent>
  );
}
