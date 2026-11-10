// Adapted from Origin UI, MIT. Exact source/revision and changes: UPSTREAM.json.
"use client";

import { RadioGroup as RadioGroupPrimitive } from "radix-ui";
import type * as React from "react";
import { cn } from "@/lib/utils";

/** Render the donor single-choice group; accepts Radix root props and emits its controlled choice callback only. Use one group per independent review mark. */
function RadioGroup({
  className,
  ...props
}: React.ComponentProps<typeof RadioGroupPrimitive.Root>) {
  return (
    <RadioGroupPrimitive.Root
      className={cn("grid gap-3", className)}
      data-slot="radio-group"
      {...props}
    />
  );
}

/** Render a donor radio option; accepts Radix item props and changes the parent choice without persistence. Use with a visible label inside RadioGroup. */
function RadioGroupItem({
  className,
  ...props
}: React.ComponentProps<typeof RadioGroupPrimitive.Item>) {
  return (
    <RadioGroupPrimitive.Item
      className={cn(
        "aspect-square size-4 shrink-0 rounded-full border border-pw-border-control shadow-xs outline-none transition-shadow motion-reduce:transition-none focus-visible:border-pw-accent focus-visible:ring-[3px] focus-visible:ring-pw-accent/50 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-pw-danger data-[state=checked]:border-pw-accent data-[state=checked]:bg-pw-accent-fill data-[state=checked]:text-pw-on-accent-fill aria-invalid:ring-pw-danger/40",
        className,
      )}
      data-slot="radio-group-item"
      {...props}
    >
      <RadioGroupPrimitive.Indicator className="flex items-center justify-center text-current">
        <svg aria-hidden="true"
          fill="currentcolor"
          height="6"
          viewBox="0 0 6 6"
          width="6"
          xmlns="http://www.w3.org/2000/svg"
        >
          <circle cx="3" cy="3" r="3" />
        </svg>
      </RadioGroupPrimitive.Indicator>
    </RadioGroupPrimitive.Item>
  );
}

export { RadioGroup, RadioGroupItem };
