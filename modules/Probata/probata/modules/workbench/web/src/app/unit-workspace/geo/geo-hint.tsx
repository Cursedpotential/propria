/** A floating hover hint for a Geo Data control (owner 2026-11-11: hover hints with floating popups). Wraps the app's
 * Radix tooltip (`@/components/ui/tooltip`, provided by AppShell's TooltipProvider). Inputs: the hint text and one
 * element to hover or focus. A disabled control gets a span wrapper, because a disabled button fires no pointer events.
 * Byline: Claude Code · Opus 5.5 · 2026-11-11.
 */
import type { ReactElement } from "react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

export function Hint({ text, children, wrap = false }: { text: string; children: ReactElement; wrap?: boolean }) {
  return <Tooltip delayDuration={250}>
    <TooltipTrigger asChild>{wrap ? <span className="pw-geo-hint-wrap">{children}</span> : children}</TooltipTrigger>
    <TooltipContent side="top" sideOffset={6} className="max-w-xs leading-snug">{text}</TooltipContent>
  </Tooltip>;
}
