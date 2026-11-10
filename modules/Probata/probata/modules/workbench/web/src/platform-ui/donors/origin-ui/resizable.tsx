// Forked from cosscom/ui @ 7e7381e23c0f0d0da11b222eb5ec210fbd045a0c.
// apps/origin/registry/default/ui/resizable.tsx; MIT, see LICENSE.md and UPSTREAM.json.
import type * as React from "react";

import { GripVerticalIcon } from "lucide-react";
import * as ResizablePrimitive from "react-resizable-panels";
import { cn } from "@/lib/utils";

/** Render Origin UI's installed-v3 resizable group; inputs/outputs follow PanelGroup.
 * Side effects: library-managed resize state. Use for desktop comparison, not phone panes.
 */
function ResizablePanelGroup({
  className,
  ...props
}: React.ComponentProps<typeof ResizablePrimitive.PanelGroup>) {
  return (
    <ResizablePrimitive.PanelGroup
      className={cn(
        "flex size-full data-[panel-group-direction=vertical]:flex-col",
        className,
      )}
      data-slot="resizable-panel-group"
      {...props}
    />
  );
}

/** Render a bounded resizable panel; accepts Panel props and caller content.
 * Side effects: library sizing. Use inside ResizablePanelGroup; drafts stay with callers.
 */
function ResizablePanel({
  ...props
}: React.ComponentProps<typeof ResizablePrimitive.Panel>) {
  return <ResizablePrimitive.Panel data-slot="resizable-panel" {...props} />;
}

/** Render Origin UI's keyboard-operable divider with an expanded pointer target.
 * Inputs: handle props and grip option. Output: separator. Side effects: panel resizing.
 * Use between desktop panels and supply an accessible name.
 */
function ResizableHandle({
  withHandle,
  className,
  ...props
}: React.ComponentProps<typeof ResizablePrimitive.PanelResizeHandle> & {
  withHandle?: boolean;
}) {
  return (
    <ResizablePrimitive.PanelResizeHandle
      className={cn(
        "relative flex w-3 shrink-0 items-center justify-center bg-pw-surface-tile after:absolute after:inset-y-0 after:left-1/2 after:w-6 after:-translate-x-1/2 focus-visible:ring-2 focus-visible:ring-pw-accent focus-visible:ring-offset-1 data-[panel-group-direction=vertical]:h-3 data-[panel-group-direction=vertical]:w-full data-[panel-group-direction=vertical]:after:left-0 data-[panel-group-direction=vertical]:after:h-6 data-[panel-group-direction=vertical]:after:w-full data-[panel-group-direction=vertical]:after:translate-x-0 data-[panel-group-direction=vertical]:after:-translate-y-1/2 [&[data-panel-group-direction=vertical]>div]:rotate-90",
        className,
      )}
      data-slot="resizable-handle"
      {...props}
    >
      {withHandle && (
        <div className="z-10 flex h-4 w-3 items-center justify-center rounded-xs border bg-pw-border-subtle">
          <GripVerticalIcon size={10} aria-hidden="true" />
        </div>
      )}
    </ResizablePrimitive.PanelResizeHandle>
  );
}

export { ResizableHandle, ResizablePanel, ResizablePanelGroup };
