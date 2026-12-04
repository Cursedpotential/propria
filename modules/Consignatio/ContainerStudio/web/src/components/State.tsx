import { AlertCircle, DatabaseZap, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";
export function Loading({ message = "Loading workspace…" }: { message?: string }) {
  return (
    <div className="state state-loading">
      <LoaderCircle size={21} className="spin" />
      <span>{message}</span>
    </div>
  );
}
export function ErrorState({ error }: { error: unknown }) {
  return (
    <div className="state state-error">
      <AlertCircle size={22} />
      <div>
        <strong>Could not load workspace</strong>
        <p>{error instanceof Error ? error.message : "The local API could not be reached."}</p>
        <small>Verify the API is running and the selected SurrealDB backend is available.</small>
      </div>
    </div>
  );
}
export function EmptyState({ title, subtitle, icon }: { title: string; subtitle: string; icon?: ReactNode }) {
  return (
    <div className="state empty">
      <span className="empty-icon">{icon ?? <DatabaseZap size={26} />}</span>
      <strong>{title}</strong>
      <p>{subtitle}</p>
    </div>
  );
}
export function Tag({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "teal" | "yellow" | "red" | "blue";
}) {
  return <span className={"tag tag-" + tone}>{children}</span>;
}
export function ShortId({ id }: { id: string }) {
  return (
    <code className="mono" title={id}>
      {id.length > 26 ? id.slice(0, 14) + "…" + id.slice(-7) : id}
    </code>
  );
}
export function DateText({ value }: { value?: string }) {
  return (
    <span className="mono">
      {value
        ? new Date(value).toLocaleString(undefined, {
            month: "short",
            day: "numeric",
            hour: "numeric",
            minute: "2-digit",
          })
        : "—"}
    </span>
  );
}
