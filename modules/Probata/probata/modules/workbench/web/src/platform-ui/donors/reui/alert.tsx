// Forked from keenthemes/reui @ 067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a.
// Upstream: registry-reui/bases/radix/reui/alert.tsx. MIT; see LICENSE.md and UPSTREAM.md.
// Adapted by Codex · GPT-6 · 2026-10-20; only existing Probata semantic tokens.
import type * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const alertVariants = cva(
  [
    "relative w-full text-sm border has-[>svg]:grid-cols-[calc(var(--spacing)*3)_1fr] grid-cols-[0_1fr] grid gap-y-0.5 items-center [&>svg:not([class*=size-])]:size-4",
    "has-[>[data-slot=alert-title]+[data-slot=alert-description]]:[&_[data-slot=alert-action]]:sm:row-end-3",
    "has-[>[data-slot=alert-title]+[data-slot=alert-description]]:items-start",
    "has-[>[data-slot=alert-title]+[data-slot=alert-description]]:[&_svg]:translate-y-0.5",
    "rounded-pw-control",
    "px-3",
    "py-2.5",
    "has-[>svg]:gap-x-2.5",
  ],
  {
    variants: {
      variant: {
        default: "bg-pw-surface text-pw-text-primary",
        destructive:
          "border-pw-danger/30 bg-pw-danger/4 [&>svg]:text-pw-danger",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

/** Render ReUI's responsive alert container with existing default/destructive tokens.
 * Inputs: div props and variant. Output: alert, or caller-specified status role.
 * Side effects: assistive announcement. Use for result feedback, not approval state.
 */
function Alert({
  className,
  variant,
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof alertVariants>) {
  return (
    <div
      data-slot="alert"
      role="alert"
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  )
}

/** Render a wrapping alert title; accepts div props, has no side effects.
 * Use inside Alert to name the result state without clipping long explanations.
 */
function AlertTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-title"
      className={cn(
        "col-start-2 min-w-0 break-words min-h-4 font-medium tracking-tight",
        className
      )}
      {...props}
    />
  )
}

/** Render ReUI's explanatory content slot; accepts div props, has no side effects.
 * Use for the reason and recovery guidance below AlertTitle.
 */
function AlertDescription({
  className,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-description"
      className={cn(
        "text-pw-text-muted col-start-2 grid justify-items-start gap-1 text-sm [&_p]:leading-relaxed",
        className
      )}
      {...props}
    />
  )
}

/** Place a supplied recovery action below content on phones and alongside on desktop.
 * Inputs: div props and action children. Output: responsive slot; no own side effects.
 * Use inside Alert instead of constructing another action layout.
 */
function AlertAction({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-action"
      className={cn(
        "flex gap-1.5 max-sm:col-start-2 max-sm:mt-2 max-sm:justify-start sm:col-start-3 sm:row-start-1 sm:justify-end sm:self-center",
        className
      )}
      {...props}
    />
  )
}

export { Alert, AlertTitle, AlertDescription, AlertAction }
