// Forked from keenthemes/reui @ 067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a.
// Upstream: registry/bases/radix/ui/tabs.tsx. MIT; see LICENSE.md and UPSTREAM.md.
// Adapted by Codex · GPT-6 · 2026-10-20 for Probata's existing Radix/Tailwind tokens.

import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"
import { Tabs as TabsPrimitive } from "radix-ui"

/** Compose controlled Radix tabs; accepts Root props and returns keyboard-managed panels.
 * Side effects: Radix focus/callbacks. Use for local sections, not application routes.
 */
function Tabs({
  className,
  orientation = "horizontal",
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Root>) {
  return (
    <TabsPrimitive.Root
      data-slot="tabs"
      orientation={orientation}
      data-orientation={orientation}
      className={cn(
        "group/tabs flex min-w-0 data-[orientation=horizontal]:flex-col",
        className
      )}
      {...props}
    />
  )
}

const tabsListVariants = cva(
  "group/tabs-list inline-flex w-fit items-center justify-center rounded-pw-control p-1 text-pw-text-muted group-data-[orientation=vertical]/tabs:h-fit group-data-[orientation=vertical]/tabs:flex-col",
  {
    variants: {
      variant: {
        default: "bg-pw-surface-tile",
        line: "gap-1 bg-transparent",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

/** Render a donor tab list with token-based default/line styling.
 * Inputs: Radix list props and variant. Output: tablist. Side effects: Radix roving focus.
 * Use with TabsTrigger; do not substitute a navigation menu.
 */
function TabsList({
  className,
  variant = "default",
  ...props
}: React.ComponentProps<typeof TabsPrimitive.List> &
  VariantProps<typeof tabsListVariants>) {
  return (
    <TabsPrimitive.List
      data-slot="tabs-list"
      data-variant={variant}
      className={cn(tabsListVariants({ variant }), className)}
      {...props}
    />
  )
}

/** Render a donor tab trigger with installed Radix state selectors and visible focus.
 * Inputs: Radix trigger props. Output: selectable tab. Side effects: focus/activation.
 * Use within TabsList; disabled rationale belongs beside the list.
 */
function TabsTrigger({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      data-slot="tabs-trigger"
      className={cn(
        "relative inline-flex min-h-11 flex-1 items-center justify-center rounded-pw-control px-3 py-2 text-sm font-medium whitespace-normal transition-colors group-data-[orientation=vertical]/tabs:w-full group-data-[orientation=vertical]/tabs:justify-start focus-visible:border-pw-accent focus-visible:ring-[3px] focus-visible:ring-pw-accent/50 focus-visible:outline-1 focus-visible:outline-pw-accent disabled:cursor-not-allowed disabled:opacity-60 text-pw-text-muted hover:text-pw-text-primary [&_svg]:pointer-events-none [&_svg]:shrink-0",
        "group-data-[variant=line]/tabs-list:bg-transparent group-data-[variant=line]/tabs-list:data-[state=active]:border-transparent group-data-[variant=line]/tabs-list:data-[state=active]:bg-transparent",
        " data-[state=active]:border-pw-border-control data-[state=active]:bg-pw-border-control/30 data-[state=active]:text-pw-text-primary",
        "after:absolute after:bg-pw-text-primary after:opacity-0 after:transition-opacity group-data-[orientation=horizontal]/tabs:after:inset-x-0 group-data-[orientation=horizontal]/tabs:after:bottom-0 group-data-[orientation=horizontal]/tabs:after:h-0.5 group-data-[orientation=vertical]/tabs:after:inset-y-0 group-data-[orientation=vertical]/tabs:after:-right-1 group-data-[orientation=vertical]/tabs:after:w-0.5 group-data-[variant=line]/tabs-list:data-[state=active]:after:opacity-100",
        className
      )}
      {...props}
    />
  )
}

/** Render the donor's active panel with a visible keyboard outline.
 * Inputs: Radix content props. Output: tabpanel. Side effects: Radix mount lifecycle.
 * Use under Tabs; retained editor state must live in the owning module.
 */
function TabsContent({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Content>) {
  return (
    <TabsPrimitive.Content
      data-slot="tabs-content"
      className={cn("min-w-0 flex-1 outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-pw-accent", className)}
      {...props}
    />
  )
}

export { Tabs, TabsList, TabsTrigger, TabsContent }
