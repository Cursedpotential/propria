// Byline: Claude Code · Opus 5.5 · 2026-09-26 (shadcn checkbox over the unified radix-ui package,
// same import pattern as dialog.tsx / dropdown-menu.tsx; react-checkbox ships inside radix-ui 1.4)
"use client";

import * as React from "react";
import { CheckIcon } from "lucide-react";
import { Checkbox as CheckboxPrimitive } from "radix-ui";

import { cn } from "@/lib/utils";

function Checkbox({ className, ...props }: React.ComponentProps<typeof CheckboxPrimitive.Root>) {
  return (
    <CheckboxPrimitive.Root
      data-slot="checkbox"
      className={cn(
        "peer border-pw-border-control bg-pw-border-control/30 data-[state=checked]:text-pw-on-accent-fill data-[state=checked]:bg-pw-accent-fill data-[state=checked]:border-pw-accent focus-visible:border-pw-accent focus-visible:ring-pw-accent/50 aria-invalid:ring-pw-danger/40 aria-invalid:border-pw-danger size-4 shrink-0 rounded-[4px] border shadow-xs transition-shadow outline-none focus-visible:ring-[3px] disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      {...props}
    >
      <CheckboxPrimitive.Indicator
        data-slot="checkbox-indicator"
        className="grid place-content-center text-current transition-none"
      >
        <CheckIcon className="size-3.5" />
      </CheckboxPrimitive.Indicator>
    </CheckboxPrimitive.Root>
  );
}

export { Checkbox };
