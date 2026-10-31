import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useMutation } from "@tanstack/react-query";
import { Dialog as DialogPrimitive } from "radix-ui";
import { Icon } from "@/donors/dremio/dremio-ui";
import { useOperatingMode } from "@/lib/fixed-case-context";
import { markContainer, markPackage, newRequestKey, readIntakeTree, type IntakeContainerSummary, type IntakeEntry, type MarkContainerReceipt, type MarkPackageReceipt } from "@/lib/intake-client";
import { baseName, collectMemberPaths, middleTruncate, packageSelectors, type SelectedItem } from "@/lib/intake-selection";

/** Modal shell for the Mark dialogs.
 * Inputs: open state, title, description, children and the element to focus first. Output: a modal with `role=dialog`, `aria-modal`, a focus trap, Esc to cancel and focus return to the pressed button.
 * Effects: portals into the dark workspace shell so the charcoal tokens apply; fades in over 150 ms with a 4 px rise (0 ms under reduced motion). Choose it for any native confirm dialog on this surface.
 */
function IntakeDialog({ open, onClose, title, description, children, initialFocus }: { open: boolean; onClose: () => void; title: string; description: string; children: ReactNode; initialFocus: React.RefObject<HTMLElement | null> }) {
  const host = typeof document === "undefined" ? undefined : (document.querySelector<HTMLElement>(".pw-shell") ?? undefined);
  return (
    <DialogPrimitive.Root open={open} onOpenChange={(next) => { if (!next) onClose(); }}>
      <DialogPrimitive.Portal container={host}>
        <DialogPrimitive.Overlay className="intake-dialog__overlay" />
        <DialogPrimitive.Content className="intake-dialog dremio-ui" onOpenAutoFocus={(event) => { event.preventDefault(); initialFocus.current?.focus(); }}>
          <DialogPrimitive.Title className="intake-dialog__title">{title}</DialogPrimitive.Title>
          <DialogPrimitive.Description className="intake-dialog__description">{description}</DialogPrimitive.Description>
          {children}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}

/** Read-only key/value rows shown in a dialog. */
function Facts({ rows }: { rows: Array<[string, ReactNode]> }) {
  return <dl className="intake-dialog__facts">{rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

/** Confirm marking one folder or archive as a container.
 * Inputs: the root, the folder or archive `entry`, the extracted `sibling` or archive when the pair exists, and open/close/submitted callbacks. Output: a dialog with an optional Label (defaults to the base name),
 * read-only root, path and kind, and no format, parser, party or device field. Effects: POST `/containers` with an `Idempotency-Key` minted when the dialog opens and reused by every retry and double click;
 * nothing is moved, copied or deleted. Enter submits, Esc cancels. Choose it from the selection tray.
 */
export function MarkContainerDialog({ root, entry, sibling, open, onClose, onSubmitted }: { root: string; entry: IntakeEntry; sibling?: IntakeEntry; open: boolean; onClose: () => void; onSubmitted: (receipt: MarkContainerReceipt & { label: string }) => void }) {
  // The form mounts only while open, so each open mints a fresh request key.
  return open ? <ContainerForm root={root} entry={entry} sibling={sibling} onClose={onClose} onSubmitted={onSubmitted} /> : null;
}

function ContainerForm({ root, entry, sibling, onClose, onSubmitted }: { root: string; entry: IntakeEntry; sibling?: IntakeEntry; onClose: () => void; onSubmitted: (receipt: MarkContainerReceipt & { label: string }) => void }) {
  const mode = useOperatingMode();
  const [requestKey] = useState(() => newRequestKey());
  const defaultLabel = baseName(entry.path);
  const [label, setLabel] = useState(defaultLabel);
  const nameRef = useRef<HTMLInputElement>(null);
  const mutation = useMutation({
    mutationFn: () => markContainer({ root, path: entry.path, label: label.trim() || undefined, request_key: requestKey }, mode),
    onSuccess: (receipt) => onSubmitted({ ...receipt, label: label.trim() || defaultLabel }),
  });
  const tooLong = label.length > 120;
  const submit = (event: FormEvent) => { event.preventDefault(); if (!tooLong && !mutation.isPending) mutation.mutate(); };
  return (
    <IntakeDialog open onClose={onClose} title="Mark container" description="Marking saves a catalog mark and a manifest next to the files. It moves, copies and deletes nothing." initialFocus={nameRef}>
      <form onSubmit={submit}>
        <label className="intake-field">Label (optional)
          <input ref={nameRef} type="text" value={label} maxLength={140} aria-invalid={tooLong} aria-describedby="container-label-help" onChange={(event) => setLabel(event.target.value)} />
        </label>
        <p id="container-label-help" className={tooLong ? "intake-field__error" : "intake-field__help"}>{tooLong ? "Labels are at most 120 characters." : `Defaults to ${defaultLabel}. At most 120 characters.`}</p>
        <Facts rows={[["Root", root], ["Path", <code key="p" title={entry.path}>{entry.path}</code>], ["Kind", entry.kind], ...(sibling ? [["Marked together", <code key="s" title={sibling.path}>{`${sibling.path} (${sibling.kind})`}</code>] as [string, ReactNode]] : [])]} />
        {sibling && <p className="intake-field__help">The archive and its extracted copy are one container; work runs on the extracted files and the archive stays untouched.</p>}
        {mutation.isError && <div role="alert" className="intake-alert">{`Couldn't mark ${entry.path}: ${mutation.error instanceof Error ? mutation.error.message : "request failed"}`}</div>}
        <div className="intake-dialog__actions">
          <button type="button" className="intake-btn intake-btn--secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="intake-btn intake-btn--primary" disabled={tooLong || mutation.isPending}>{mutation.isPending ? <><Icon name="interface/spinner" size={16} className="intake-spin" /> Marking…</> : mutation.isError ? "Retry" : "Mark container"}</button>
        </div>
      </form>
    </IntakeDialog>
  );
}

/** Confirm marking a named subset of one container as a package.
 * Inputs: the container summary, the checked items, and open/close/submitted callbacks. Output: a dialog with a required Name (1 to 120 characters; a server uniqueness error shows inline),
 * the container, a member count read from the tree API (informational, it never blocks Mark), and an "also in <package>" chip for members that are already in another package (overlap is allowed).
 * Effects: POST `/containers/{id}/packages` with an `Idempotency-Key` minted when the dialog opens and reused by retries and double clicks. The body holds selectors, not files: a selected folder goes as a
 * trailing-slash path that the server resolves page by page, and a checked file goes as its own path, so a huge folder cannot exceed Intake's request bound. The dialog also reads folder pages to show the count.
 * Choose it from the tray.
 */
export function MarkPackageDialog({ container, members, open, onClose, onSubmitted }: { container: IntakeContainerSummary; members: SelectedItem[]; open: boolean; onClose: () => void; onSubmitted: (receipt: MarkPackageReceipt & { name: string }) => void }) {
  return open ? <PackageForm container={container} members={members} onClose={onClose} onSubmitted={onSubmitted} /> : null;
}

function PackageForm({ container, members, onClose, onSubmitted }: { container: IntakeContainerSummary; members: SelectedItem[]; onClose: () => void; onSubmitted: (receipt: MarkPackageReceipt & { name: string }) => void }) {
  const mode = useOperatingMode();
  const [requestKey] = useState(() => newRequestKey());
  const [name, setName] = useState("");
  const [count, setCount] = useState<{ status: "counting" | "ready" | "error"; total: number; progress: string; error?: string }>({ status: "counting", total: 0, progress: "" });
  const nameRef = useRef<HTMLInputElement>(null);
  const selectors = useMemo(() => packageSelectors(members), [members]);
  useEffect(() => {
    const controller = new AbortController();
    collectMemberPaths(members, (args) => readIntakeTree(args, controller.signal), controller.signal, (folder, found) => setCount((previous) => ({ ...previous, progress: `Counting files in ${folder || "root"}: ${found.toLocaleString("en-US")} found` })))
      .then((paths) => setCount({ status: "ready", total: paths.length, progress: "" }), (error: unknown) => { if (!controller.signal.aborted) setCount({ status: "error", total: 0, progress: "", error: error instanceof Error ? error.message : "request failed" }); });
    return () => controller.abort();
  }, [members]);
  const mutation = useMutation({
    mutationFn: () => markPackage(container.container_id, { name: name.trim(), members: selectors, request_key: requestKey }, mode),
    onSuccess: (receipt) => onSubmitted({ ...receipt, name: name.trim() }),
  });
  const trimmed = name.trim();
  const invalid = trimmed.length < 1 || trimmed.length > 120;
  const overlaps = members.flatMap((item) => item.entry.marks.filter((mark) => mark.kind === "package").map((mark) => ({ path: item.entry.path, package: mark.name })));
  const submit = (event: FormEvent) => { event.preventDefault(); if (!invalid && selectors.length > 0 && !mutation.isPending) mutation.mutate(); };
  return (
    <IntakeDialog open onClose={onClose} title="Mark package" description="A package is the processing unit: a group of files in this container that belong together. Marking moves nothing." initialFocus={nameRef}>
      <form onSubmit={submit}>
        <label className="intake-field">Name
          <input ref={nameRef} type="text" required value={name} maxLength={140} aria-invalid={trimmed.length > 120} aria-describedby="package-name-help" onChange={(event) => setName(event.target.value)} />
        </label>
        <p id="package-name-help" className={trimmed.length > 120 ? "intake-field__error" : "intake-field__help"}>Required, 1 to 120 characters, unique within the container.</p>
        <Facts rows={[["Container", container.label || container.path], ["Members", count.status === "ready" ? count.total.toLocaleString("en-US") : count.status === "error" ? "unknown" : "…"]]} />
        {count.status === "counting" && <p role="status" className="intake-field__help">{count.progress || "Counting files…"}</p>}
        {count.status === "error" && <p role="status" className="intake-field__help">{`Couldn't count the selected files: ${count.error}. Marking does not need the count; the server resolves the folders itself.`}</p>}
        {count.status === "ready" && count.total === 0 && <p role="status" className="intake-field__help">The live listing shows no files under the selection. The server checks the container's members when you mark.</p>}
        {overlaps.length > 0 && <ul className="intake-chips" aria-label="Members already in another package">{overlaps.slice(0, 8).map((overlap) => <li key={`${overlap.path}-${overlap.package}`} className="intake-chip" title={overlap.path}>{`${middleTruncate("", overlap.path).replace(/^\//, "")}: also in ${overlap.package}`}</li>)}{overlaps.length > 8 && <li className="intake-chip">{`+${overlaps.length - 8} more`}</li>}</ul>}
        {mutation.isError && <div role="alert" className="intake-alert">{`Couldn't mark package ${trimmed}: ${mutation.error instanceof Error ? mutation.error.message : "request failed"}`}</div>}
        <div className="intake-dialog__actions">
          <button type="button" className="intake-btn intake-btn--secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="intake-btn intake-btn--primary" disabled={invalid || selectors.length === 0 || mutation.isPending}>{mutation.isPending ? <><Icon name="interface/spinner" size={16} className="intake-spin" /> Marking…</> : mutation.isError ? "Retry" : "Mark package"}</button>
        </div>
      </form>
    </IntakeDialog>
  );
}
