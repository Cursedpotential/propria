// Adapted from Origin UI, MIT. Exact source/revision and changes: UPSTREAM.json.
"use client";

import { ChevronDownIcon } from "lucide-react";
import { Accordion as AccordionPrimitive } from "radix-ui";
import type * as React from "react";
import { cn } from "@/lib/utils";

/** Render the donor accordion root; accepts Radix props, returns disclosure state and changes only local open state. Prefer this for independently expandable result sections. */
function Accordion({
  ...props
}: React.ComponentProps<typeof AccordionPrimitive.Root>) {
  return <AccordionPrimitive.Root data-slot="accordion" {...props} />;
}

/** Group one donor disclosure; accepts Radix item props, returns a bordered section and has no persistence side effects. Use inside Accordion. */
function AccordionItem({
  className,
  ...props
}: React.ComponentProps<typeof AccordionPrimitive.Item>) {
  return (
    <AccordionPrimitive.Item
      className={cn("min-w-0 border-b border-pw-border-subtle last:border-b-0", className)}
      data-slot="accordion-item"
      {...props}
    />
  );
}

/** Render the donor disclosure button; accepts Radix trigger props, returns keyboard-accessible expansion and changes only open state. Use inside AccordionItem. */
function AccordionTrigger({
  className,
  children,
  ...props
}: React.ComponentProps<typeof AccordionPrimitive.Trigger>) {
  return (
    <AccordionPrimitive.Header className="flex">
      <AccordionPrimitive.Trigger
        className={cn(
          "flex min-h-11 min-w-0 flex-1 items-center justify-between gap-4 rounded-pw-control py-4 text-left font-semibold text-sm outline-none transition-all motion-reduce:transition-none hover:underline focus-visible:border-pw-accent focus-visible:ring-[3px] focus-visible:ring-pw-accent/50 disabled:pointer-events-none disabled:opacity-50 [&[data-state=open]>svg]:rotate-180",
          className,
        )}
        data-slot="accordion-trigger"
        {...props}
      >
        {children}
        <ChevronDownIcon
          aria-hidden="true"
          className="pointer-events-none shrink-0 opacity-60 transition-transform duration-200 motion-reduce:transition-none"
          size={16}
        />
      </AccordionPrimitive.Trigger>
    </AccordionPrimitive.Header>
  );
}

/** Render the donor disclosure body; accepts Radix content props, returns expandable content without data writes. Use for result details beneath its trigger. */
function AccordionContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof AccordionPrimitive.Content>) {
  return (
    <AccordionPrimitive.Content
      className="overflow-hidden text-sm data-[state=closed]:animate-accordion-up data-[state=open]:animate-accordion-down motion-reduce:animate-none"
      data-slot="accordion-content"
      {...props}
    >
      <div className={cn("pt-0 pb-4", className)}>{children}</div>
    </AccordionPrimitive.Content>
  );
}

export { Accordion, AccordionContent, AccordionItem, AccordionTrigger };
