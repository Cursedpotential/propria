// Forked from cosscom/ui @ 7e7381e23c0f0d0da11b222eb5ec210fbd045a0c.
// apps/origin/registry/default/ui/popover.tsx; MIT, see LICENSE.md and UPSTREAM.json.

import { Popover as PopoverPrimitive } from "radix-ui";
import type * as React from "react";
import { cn } from "@/lib/utils";

/** Compose Origin UI's existing-Radix popover; accepts Root state and callbacks.
 * Output: popover context. Side effects: library-managed visibility/focus.
 * Use for brief source support; use the existing Sheet for long technical details.
 */
function Popover({
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Root>) {
  return <PopoverPrimitive.Root data-slot="popover" {...props} />;
}

/** Render the donor trigger; inputs follow Radix Trigger, output is a button/asChild.
 * Side effects: opens the popover. Use with a labelled native control.
 */
function PopoverTrigger({
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Trigger>) {
  return <PopoverPrimitive.Trigger data-slot="popover-trigger" {...props} />;
}

/** Render Origin UI's portalled, collision-aware source detail surface.
 * Inputs: Content props, alignment and arrow option. Output: focus-managed popup.
 * Side effects: focus/portal. Supply aria-label; use Sheet for long reading.
 */
function PopoverContent({
  className,
  align = "center",
  sideOffset = 4,
  showArrow = false,
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Content> & {
  showArrow?: boolean;
}) {
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Content
        align={align}
        className={cn(
          "data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 z-50 w-72 rounded-pw-control border bg-pw-surface-raised p-4 text-pw-text-primary shadow-md outline-hidden data-[state=closed]:animate-out data-[state=open]:animate-in",
          "max-w-[calc(100vw-2rem)] max-h-[var(--radix-popover-content-available-height)] overflow-y-auto break-words motion-reduce:animate-none",
          className,
        )}
        data-slot="popover-content"
        sideOffset={sideOffset}
        {...props}
      >
        {props.children}
        {showArrow && (
          <PopoverPrimitive.Arrow className="-my-px fill-pw-surface-raised drop-shadow-[0_1px_0_var(--pw-color-border-subtle)]" />
        )}
      </PopoverPrimitive.Content>
    </PopoverPrimitive.Portal>
  );
}

/** Anchor a donor popover to a caller element; takes Anchor props with no I/O.
 * Use when the anchor and opening control differ.
 */
function PopoverAnchor({
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Anchor>) {
  return <PopoverPrimitive.Anchor data-slot="popover-anchor" {...props} />;
}

export { Popover, PopoverAnchor, PopoverContent, PopoverTrigger };
