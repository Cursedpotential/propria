import type { ReactNode } from "react";
import type { PlatformError } from "@/lib/platform-workbench-api";

export const pane = "min-w-0 rounded-pw-card border bg-pw-surface";
export const secondary = "text-sm text-pw-text-secondary";
export const focus = "focus-visible:rounded-pw-control focus-visible:outline-2 focus-visible:outline-pw-accent";
export const row = "flex min-w-0 items-start gap-3 px-4 py-3";

export function PreviewPage({ title, example, children }: {
  title: string;
  example: boolean;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto grid max-w-[90rem] gap-5 px-4 py-6 sm:px-8 sm:py-8">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b pb-4">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="text-sm text-pw-attention">
          {example ? "Disconnected preview · illustrative data only" : "Platform API disconnected"}
        </p>
      </header>
      {children}
    </main>
  );
}

export function Failure({ title, error }: { title: string; error: PlatformError }) {
  return (
    <div role="alert" className="rounded-pw-control border border-pw-danger/70 bg-pw-danger/10 p-3">
      <p className="font-semibold">{title}</p>
      <p className="mt-1 break-words text-sm">{error.detail}</p>
      <Details value={{ error: error.error }} />
    </div>
  );
}

export function Details({ value, children }: { value?: unknown; children?: ReactNode }) {
  return (
    <details className="mt-2 text-sm text-pw-text-secondary">
      <summary className={`w-fit cursor-pointer ${focus}`}>Details</summary>
      {children}
      {value !== undefined && (
        <pre className="mt-2 whitespace-pre-wrap break-all text-xs">{JSON.stringify(value, null, 2)}</pre>
      )}
    </details>
  );
}

const dateTime = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" });

export function displayDate(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "" || value === 0 || value === "0") return "Unknown";
  const date = new Date(typeof value === "string" && /^\d+$/.test(value) ? Number(value) : value);
  return Number.isNaN(date.getTime()) ? "Unknown" : dateTime.format(date);
}
