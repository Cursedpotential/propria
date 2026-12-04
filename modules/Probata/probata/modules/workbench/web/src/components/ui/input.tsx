import * as React from "react";

import { cn } from "@/lib/utils";

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "file:text-pw-text-primary placeholder:text-pw-text-muted selection:bg-pw-accent-fill selection:text-pw-on-accent-fill bg-pw-border-control/30 border-pw-border-control h-9 w-full min-w-0 rounded-pw-control border px-3 py-1 text-base shadow-xs transition-[color,box-shadow] outline-none file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50 md:text-sm",
        "focus-visible:border-pw-accent focus-visible:ring-pw-accent/50 focus-visible:ring-[3px]",
        " aria-invalid:ring-pw-danger/40 aria-invalid:border-pw-danger",
        className
      )}
      {...props}
    />
  );
}

export { Input };
