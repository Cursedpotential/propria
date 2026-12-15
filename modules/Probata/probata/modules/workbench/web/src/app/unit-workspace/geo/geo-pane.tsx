import { useRef, useState } from "react";

export function usePaneSize(name: string, initial: number, min: number, max: number) {
  const key = "propria.gps.layout." + name;
  const clamp = (n: number) => Math.max(min, Math.min(max, n));
  const [size, setSize] = useState(() => {
    try {
      const n = Number(localStorage.getItem(key));
      if (Number.isFinite(n) && n > 0) return clamp(n);
    } catch {
      /* Browser storage disabled. */
    }
    return initial;
  });
  const set = (n: number) => {
    const value = clamp(Math.round(n));
    setSize(value);
    try {
      localStorage.setItem(key, String(value));
    } catch {
      /* Keep the current layout in memory. */
    }
  };
  return { size, set, initial, min, max };
}

export function Grip({
  pane,
  label,
  across = false,
}: {
  pane: ReturnType<typeof usePaneSize>;
  label: string;
  across?: boolean;
}) {
  const drag = useRef<{ start: number; size: number; scale: number } | null>(null);
  return (
    <div
      role="separator"
      tabIndex={0}
      aria-label={label}
      title={label + " · Drag or use arrows · Double-click to reset"}
      aria-orientation={across ? "vertical" : "horizontal"}
      className="gt-grip"
      aria-valuenow={pane.size}
      aria-valuemin={pane.min}
      aria-valuemax={pane.max}
      aria-valuetext={pane.size + (across ? " percent" : " pixels")}
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        const parent = e.currentTarget.parentElement;
        const width = parent?.clientWidth || 1;
        const size =
          across && parent
            ? ((e.currentTarget.getBoundingClientRect().left - parent.getBoundingClientRect().left) * 100) / width
            : pane.size;
        drag.current = { start: across ? e.clientX : e.clientY, size, scale: across ? 100 / width : 1 };
      }}
      onLostPointerCapture={() => {
        drag.current = null;
      }}
      onPointerMove={(e) => {
        const d = drag.current;
        if (d && e.currentTarget.hasPointerCapture(e.pointerId)) {
          pane.set(d.size + ((across ? e.clientX : e.clientY) - d.start) * d.scale);
        }
      }}
      onDoubleClick={() => pane.set(pane.initial)}
      onKeyDown={(e) => {
        if (e.key === "Home") pane.set(pane.min);
        else if (e.key === "End") pane.set(pane.max);
        else if (e.key === "Enter") pane.set(pane.initial);
        else if (e.key === (across ? "ArrowLeft" : "ArrowUp")) pane.set(pane.size - (across ? 2 : 24));
        else if (e.key === (across ? "ArrowRight" : "ArrowDown")) pane.set(pane.size + (across ? 2 : 24));
        else return;
        e.preventDefault();
      }}
    />
  );
}
