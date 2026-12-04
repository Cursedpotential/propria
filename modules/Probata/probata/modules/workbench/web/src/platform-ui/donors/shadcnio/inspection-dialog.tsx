// Forked from shadcnio/ui @ f4d135abd4fea3f5e8fc5a24533633a0518dc4bd.
// apps/v4/examples/radix/dialog-sticky-footer.tsx; MIT, see LICENSE.md and UPSTREAM.json.
import type { ReactElement, ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

/** Inspect caller-rendered content using the donor's scrolling body and fixed footer.
 * Inputs: trigger, title, description, content and optional footer actions.
 * Output: existing Radix dialog. Side effects: modal focus/scroll lock, supplied actions.
 * Use with the retained SBV/media renderer; it neither resolves sources nor saves case work.
 */
export function InspectionDialog({
  trigger,
  title,
  description,
  children,
  actions,
}: {
  trigger: ReactElement;
  title: string;
  description: string;
  children: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <Dialog>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent
        showCloseButton={false}
        className="flex max-h-[calc(100dvh-2rem)] flex-col p-4 sm:max-w-3xl motion-reduce:animate-none"
      >
        <DialogHeader>
          <DialogTitle className="break-words">{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div
          tabIndex={0}
          role="region"
          aria-label="Inspected content"
          className="min-h-0 max-h-[50dvh] overflow-y-auto break-words p-1 outline-none focus-visible:ring-2 focus-visible:ring-pw-accent"
        >
          {children}
        </div>
        <DialogFooter className="shrink-0 gap-2">
          {actions}
          <DialogClose asChild>
            <Button type="button" variant="outline" className="min-h-11">
              Close inspection
            </Button>
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
