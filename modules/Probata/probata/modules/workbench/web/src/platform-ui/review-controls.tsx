// Byline: Codex · GPT-6 · 2026-10-20. Probata adapters over retained and forked donors.
import { useId, type ReactNode } from "react";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "./donors/reui/tabs";
import { Alert, AlertTitle, AlertDescription, AlertAction } from "./donors/reui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";

export type ReviewStatus = {
  label: string;
  tone?: "neutral" | "attention" | "error";
};

/** Display a caller-supplied review state without inferring approval or persistence.
 * Inputs: plain label and optional tone. Output: noninteractive labelled chip.
 * Side effects: none. Use for state; use ReviewSelection for an editable selection.
 */
export function ReviewStatusChip({ label, tone = "neutral" }: ReviewStatus) {
  return (
    <Badge
      variant={tone === "error" ? "destructive" : tone === "attention" ? "secondary" : "outline"}
      className="max-w-full whitespace-normal break-words"
    >
      {label}
    </Badge>
  );
}

/** Keep source identity visible while leaving navigation with the owning module.
 * Inputs: source title, summary, status and optional action elements.
 * Output: wrapping source header. Side effects: only caller-provided actions.
 * Use inside a reader; it does not replace application navigation or a source resolver.
 */
export function ReviewSourceHeader({
  title,
  summary,
  status,
  actions,
}: {
  title: string;
  summary: string;
  status?: ReviewStatus;
  actions?: ReactNode;
}) {
  return (
    <header className="flex min-w-0 flex-wrap items-start justify-between gap-3 border-b border-pw-border-subtle p-4">
      <div className="min-w-0 flex-1 basis-64 space-y-2">
        <h2 className="break-words text-xl font-semibold">{title}</h2>
        <p className="break-words text-sm text-pw-text-muted">{summary}</p>
        {status && <ReviewStatusChip {...status} />}
      </div>
      {actions && <div className="flex max-w-full flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

/** Render an exact caller-controlled selection with a visible unavailable reason.
 * Inputs: label, boolean/mixed state, callback and optional disabled rationale.
 * Output: labelled checkbox. Side effects: calls onCheckedChange only on user input.
 * Use for transient selection or adapter-owned marks; it does not save or imply saved state.
 */
export function ReviewSelection({
  label,
  checked,
  onCheckedChange,
  disabledReason,
}: {
  label: string;
  checked: boolean | "indeterminate";
  onCheckedChange: (checked: boolean) => void;
  disabledReason?: string;
}) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
        <Checkbox
          id={id}
          checked={checked}
          disabled={Boolean(disabledReason)}
          aria-describedby={disabledReason ? `${id}-reason` : undefined}
          className="data-[state=indeterminate]:bg-pw-accent-fill data-[state=indeterminate]:text-pw-on-accent-fill"
          onCheckedChange={(next) => onCheckedChange(next === true)}
        />
        <span className="break-words">{label}</span>
      </label>
      {disabledReason && (
        <p id={`${id}-reason`} className="max-w-prose text-sm text-pw-text-muted">
          {disabledReason}
        </p>
      )}
    </div>
  );
}

/** Show source details in the existing modal sheet with keyboard focus return.
 * Inputs: trigger label, title, explanation and caller-rendered details.
 * Output: full-width phone / bounded desktop drawer. Side effects: modal focus and scroll lock.
 * Use for secondary details; keep primary reading and persistent writers outside.
 */
export function ReviewDetailsDrawer({
  triggerLabel = "Source details",
  title,
  description,
  children,
}: {
  triggerLabel?: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button type="button" variant="outline" className="min-h-11">
          {triggerLabel}
        </Button>
      </SheetTrigger>
      <SheetContent
        showCloseButton={false}
        className="w-full max-w-full overflow-y-auto sm:max-w-lg motion-reduce:animate-none motion-reduce:transition-none"
      >
        <SheetHeader>
          <SheetTitle className="break-words">{title}</SheetTitle>
          <SheetDescription className="break-words">{description}</SheetDescription>
          <SheetClose asChild>
            <Button type="button" variant="outline" className="mt-2 min-h-11 self-start">
              Close details
            </Button>
          </SheetClose>
        </SheetHeader>
        <div className="min-w-0 break-words px-4 pb-6">{children}</div>
      </SheetContent>
    </Sheet>
  );
}

export type ReviewResultTab = {
  id: string;
  label: string;
  content: ReactNode;
  disabledReason?: string;
};

/** Compare caller-owned results using the installed Radix keyboard and ARIA behavior.
 * Inputs: unique stable tab IDs, active enabled ID, callback, content and unavailable reasons.
 * Output: wrapping tab list and one active panel. Side effects: callback on explicit activation.
 * Use for local results; use TanStack navigation for application routes.
 */
export function ReviewResultTabs({
  label,
  tabs,
  value,
  onValueChange,
}: {
  label: string;
  tabs: readonly ReviewResultTab[];
  value: string;
  onValueChange: (value: string) => void;
}) {
  const reasonId = useId();
  return (
    <Tabs value={value} onValueChange={onValueChange} activationMode="manual">
      <TabsList
        aria-label={label}
        variant="line"
        className="w-full flex-wrap justify-start border-b border-pw-border-subtle p-2"
      >
        {tabs.map((tab, index) => (
          <TabsTrigger
            key={tab.id}
            value={tab.id}
            disabled={Boolean(tab.disabledReason)}
            aria-describedby={tab.disabledReason ? `${reasonId}-${index}` : undefined}
            className="max-w-full flex-none break-words"
          >
            {tab.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {tabs.some((tab) => tab.disabledReason) && (
        <ul className="space-y-1 px-4 pt-3 text-sm text-pw-text-muted">
          {tabs.map((tab, index) =>
            tab.disabledReason ? (
              <li id={`${reasonId}-${index}`} key={tab.id}>
                {tab.label}: {tab.disabledReason}
              </li>
            ) : null
          )}
        </ul>
      )}
      {tabs.map((tab) => (
        <TabsContent key={tab.id} value={tab.id} className="p-4">
          {tab.content}
        </TabsContent>
      ))}
    </Tabs>
  );
}

/** Place readable content ahead of wrapping controls without duplicating mobile panes.
 * Inputs: header, optional controls and primary reader. Output: bounded-width composition.
 * Side effects: none. Use as an embeddable module surface, not a global application shell.
 */
export function ReviewReadingSurface({
  header,
  controls,
  children,
}: {
  header: ReactNode;
  controls?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-label="Source review" className="mx-auto w-full min-w-0 max-w-5xl bg-pw-surface text-pw-text-primary">
      {header}
      {controls && (
        <div className="flex flex-wrap items-start gap-x-6 gap-y-2 border-b border-pw-border-subtle px-4 py-2">
          {controls}
        </div>
      )}
      <div className="min-w-0">{children}</div>
    </section>
  );
}

/** Explain an unavailable, empty or loading result without claiming successful processing.
 * Inputs: state, plain explanation and optional caller-owned recovery action.
 * Output: accessible result notice. Side effects: only the supplied action.
 * Use inside a result panel; ReviewStatusChip is for compact noninteractive status.
 */
export function ReviewResultNotice({
  state,
  message,
  action,
}: {
  state: "loading" | "empty" | "error";
  message: string;
  action?: ReactNode;
}) {
  return (
    <Alert role={state === "error" ? "alert" : "status"} variant={state === "error" ? "destructive" : "default"}>
      <AlertTitle>
        {state === "error" ? "Result unavailable" : state === "empty" ? "No findings" : "Loading result"}
      </AlertTitle>
      <AlertDescription>{message}</AlertDescription>
      {action && <AlertAction>{action}</AlertAction>}
    </Alert>
  );
}
