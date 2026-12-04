// Byline: Claude Code · Opus 5.5 · 2026-09-26
// One small flag on the item it concerns — the Workbench rule for unavailable or
// disputed data (never a banner or a caveat paragraph). Same look as the Sources
// metadata panel's flag.
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export function SmallFlag({
  children,
  title,
  tone = "attention",
  className,
}: {
  children: ReactNode;
  title?: string;
  tone?: "attention" | "info" | "hindsight";
  className?: string;
}) {
  const tones = {
    attention: "border-pw-attention bg-pw-attention/10 text-pw-attention",
    info: "border-pw-accent bg-pw-accent/10 text-pw-accent",
    hindsight: "border-pw-attention bg-pw-attention/10 text-pw-attention",
  } as const;
  return (
    <span
      title={title}
      className={cn(
        "inline-flex shrink-0 items-center border px-1 text-[9px] font-semibold uppercase leading-4",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
