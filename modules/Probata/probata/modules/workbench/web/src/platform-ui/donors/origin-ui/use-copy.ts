// Forked from cosscom/ui @ 7e7381e23c0f0d0da11b222eb5ec210fbd045a0c.
// apps/origin/hooks/use-copy.ts; MIT, see LICENSE.md and UPSTREAM.json.
import { useEffect, useRef, useState } from "react";

/** Copy exact caller-supplied text using Origin UI's clipboard hook.
 * Inputs: feedback duration. Output: copied/error state and async boolean copy result.
 * Side effects: clipboard write and bounded timer, cancelled on unmount/retry.
 * Use for source references; this does not navigate or persist review metadata.
 */
export function useCopy(duration = 1500) {
  const [copied, setCopied] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const request = useRef(0);
  useEffect(
    () => () => {
      request.current++;
      clearTimeout(timer.current);
    },
    []
  );

  const copy = async (text: string) => {
    const current = ++request.current;
    clearTimeout(timer.current);
    setCopied(false);
    setError(null);
    try {
      await navigator.clipboard.writeText(text);
      if (current !== request.current) return false;
      setCopied(true);
      timer.current = setTimeout(() => setCopied(false), duration);
      return true;
    } catch {
      if (current === request.current) setError("Could not copy. Select the reference text and copy it manually.");
      return false;
    }
  };

  return {
    copied,
    error,
    copy,
  };
}
