// Byline: Claude Code · Sonnet · 2026-10-02
// The few pieces the mobile shell adds around the Workbench's own components: the page bar, the status
// badge (shadcn Badge), and the loading / error / empty / load-more blocks (shadcn Skeleton and Button).
import { ChevronLeft } from "lucide-react";

import { errorText } from "@/components/mobile/mobile-format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { SourceStatus } from "@/lib/imported-client";
import { AppLink } from "@/lib/router-compat";
import { cn } from "@/lib/utils";

const STATUS: Record<SourceStatus, { label: string; className: string }> = {
  committed: { label: "Done", className: "border-transparent bg-pw-positive/10 text-pw-positive" },
  awaiting_review: { label: "Awaiting review", className: "border-transparent bg-pw-attention/10 text-pw-attention" },
  parked: { label: "Parked", className: "border-transparent bg-pw-attention/10 text-pw-attention" },
  failed: { label: "Failed", className: "border-transparent bg-pw-danger/10 text-pw-danger" },
  running: { label: "Running", className: "border-transparent bg-pw-accent/10 text-pw-accent" },
  not_finished: { label: "Not finished", className: "border-transparent bg-pw-surface-tile text-pw-text-muted" },
  skipped: { label: "Skipped", className: "border-transparent bg-pw-surface-tile text-pw-text-muted" },
};

export function StatusBadge({ status, className }: { status: SourceStatus; className?: string }) {
  const style = STATUS[status];
  return (
    <Badge variant="outline" className={cn("px-2.5 py-1 text-xs font-semibold", style.className, className)}>
      {style.label}
    </Badge>
  );
}

export function PageBar({ title, subtitle, back }: { title: string; subtitle?: string; back?: string }) {
  return (
    <div className="sticky top-[var(--m-header-h)] z-10 flex min-h-14 items-center gap-1 border-b border-pw-border-subtle bg-pw-canvas/95 px-2 backdrop-blur">
      {back ? (
        <Button asChild variant="ghost" size="icon" className="size-12 shrink-0 rounded-full">
          <AppLink href={back} aria-label="Back">
            <ChevronLeft className="size-6" />
          </AppLink>
        </Button>
      ) : null}
      <div className={cn("min-w-0 flex-1 py-2", back ? "" : "px-2")}>
        <h1 className="truncate text-base font-semibold leading-tight">{title}</h1>
        {subtitle ? <p className="truncate text-xs text-pw-text-muted">{subtitle}</p> : null}
      </div>
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="space-y-3 p-4" role="status" aria-label={label}>
      {[0, 1, 2].map((index) => (
        <Skeleton key={index} className="h-20 w-full" />
      ))}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="m-4 rounded-pw-inset border border-pw-danger/40 bg-pw-danger/10 p-4 text-sm" role="alert">
      <p className="font-semibold text-pw-danger">Could not load this</p>
      <p className="mt-1 text-pw-text-primary/80">{errorText(error)}</p>
      {onRetry ? (
        <Button type="button" variant="outline" onClick={onRetry} className="mt-3 h-12">
          Try again
        </Button>
      ) : null}
    </div>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="px-6 py-12 text-center text-sm text-pw-text-muted">{children}</p>;
}

export function LoadMore({
  onClick,
  loading,
  label = "Load more",
}: {
  onClick: () => void;
  loading: boolean;
  label?: string;
}) {
  return (
    <div className="p-4">
      <Button type="button" variant="outline" onClick={onClick} disabled={loading} className="h-12 w-full">
        {loading ? "Loading" : label}
      </Button>
    </div>
  );
}
