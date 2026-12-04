// Byline: Claude Code · Sonnet (agent) · 2026-07-20
import * as React from "react";

import { cn } from "@/lib/utils";

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "placeholder:text-pw-text-muted bg-pw-border-control/30 border-pw-border-control min-h-16 w-full rounded-pw-control border px-3 py-2 text-base shadow-xs transition-[color,box-shadow] outline-none disabled:cursor-not-allowed disabled:opacity-50 md:text-sm",
        "focus-visible:border-pw-accent focus-visible:ring-pw-accent/50 focus-visible:ring-[3px]",
        " aria-invalid:ring-pw-danger/40 aria-invalid:border-pw-danger",
        className
      )}
      {...props}
    />
  );
}

export { Textarea };
