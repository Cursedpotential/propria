// Forked from shadcn-ui/ui @ ba1503c64472b82256d9de95e2e62c5901a38e8b.
// apps/v4/registry/bases/radix/ui/empty.tsx; MIT, see LICENSE.md and UPSTREAM.json.
import type * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

/** Render shadcn's empty-state composition; inputs are div props and content slots.
 * Output: bounded empty surface. Side effects: none; use Alert for errors/loading.
 */
function Empty({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty"
      className={cn(
        "flex w-full min-w-0 flex-1 flex-col items-center justify-center gap-4 rounded-pw-control border border-dashed p-6 text-center text-balance",
        className
      )}
      {...props}
    />
  )
}

/** Group a donor empty-state heading and explanation; accepts div props with no side effects.
 * Use as the first child of Empty before caller recovery actions.
 */
function EmptyHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-header"
      className={cn(
        "flex max-w-sm flex-col items-center gap-2",
        className
      )}
      {...props}
    />
  )
}

const emptyMediaVariants = cva(
  "flex shrink-0 items-center justify-center [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "",
        icon: "rounded-pw-control bg-pw-surface-tile p-3 text-pw-text-muted",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

/** Render the donor empty-state media slot; inputs are div props and optional icon variant.
 * Side effects: none. Decorative icons should be aria-hidden at their call site.
 */
function EmptyMedia({
  className,
  variant = "default",
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof emptyMediaVariants>) {
  return (
    <div
      data-slot="empty-icon"
      data-variant={variant}
      className={cn(emptyMediaVariants({ variant, className }))}
      {...props}
    />
  )
}

/** Render a donor empty-state title; accepts div props with no side effects.
 * Use aria-labelledby on the containing region when the title identifies it.
 */
function EmptyTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-title"
      className={cn("text-base font-semibold", className)}
      {...props}
    />
  )
}

/** Explain an empty result using the donor description slot and caller text.
 * Inputs: paragraph props. Output: paragraph; no side effects. Do not imply a failed query is empty.
 */
function EmptyDescription({ className, ...props }: React.ComponentProps<"p">) {
  return (
    <p
      data-slot="empty-description"
      className={cn(
        "text-pw-text-muted [&>a]:underline [&>a]:underline-offset-4 [&>a:hover]:text-pw-accent",
        className
      )}
      {...props}
    />
  )
}

/** Render shadcn's bounded recovery-action slot; accepts div props and supplied actions.
 * Side effects: caller actions only. Use beneath EmptyHeader.
 */
function EmptyContent({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-content"
      className={cn(
        "flex w-full max-w-sm min-w-0 flex-col items-center text-balance",
        className
      )}
      {...props}
    />
  )
}

export {
  Empty,
  EmptyHeader,
  EmptyTitle,
  EmptyDescription,
  EmptyContent,
  EmptyMedia,
}
