import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { Slot } from "radix-ui"

import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex items-center justify-center rounded-full border border-transparent px-2 py-0.5 text-xs font-medium w-fit whitespace-nowrap shrink-0 [&>svg]:size-3 gap-1 [&>svg]:pointer-events-none focus-visible:border-pw-accent focus-visible:ring-pw-accent/50 focus-visible:ring-[3px] aria-invalid:ring-pw-danger/40 aria-invalid:border-pw-danger transition-[color,box-shadow] overflow-hidden",
  {
    variants: {
      variant: {
        default: "bg-pw-accent-fill text-pw-on-accent-fill [a&]:hover:bg-pw-accent-fill/90",
        secondary:
          "bg-pw-surface-tile text-pw-text-primary [a&]:hover:bg-pw-surface-tile/90",
        destructive:
          "bg-pw-danger text-pw-on-accent [a&]:hover:bg-pw-danger/90 focus-visible:ring-pw-danger/40",
        outline:
          "border-pw-border-subtle text-pw-text-primary [a&]:hover:bg-pw-surface-hover [a&]:hover:text-pw-text-primary",
        ghost: "[a&]:hover:bg-pw-surface-hover [a&]:hover:text-pw-text-primary",
        link: "text-pw-accent underline-offset-4 [a&]:hover:underline",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Badge({
  className,
  variant = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span"

  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant }), className)}
      {...props}
    />
  )
}

export { Badge, badgeVariants }
