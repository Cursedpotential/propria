import { useState } from "react";
import { Check, Copy, MapPin } from "lucide-react";
import { mapUrl } from "./geo-display.mjs";

export function PointActions({ coordinates, label = "recorded point" }: { coordinates?: string; label?: string }) {
  const [status, setStatus] = useState<"copied" | "manual" | null>(null);
  const url = mapUrl(coordinates);
  if (!coordinates || !url) return null;
  const Icon = status === "copied" ? Check : Copy;
  return (
    <span className="gt-point-actions" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
      <button
        type="button"
        className="gt-copy"
        aria-label={"Copy coordinates for " + label}
        title={status === "copied" ? "Copied" : "Copy " + coordinates}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(coordinates);
            setStatus("copied");
          } catch {
            setStatus("manual");
          }
        }}
      >
        <Icon size={13} aria-hidden />
      </button>
      <a
        className="gt-copy"
        aria-label={"Open " + label + " in Google Maps"}
        title={"Google Maps · " + coordinates}
        href={url}
        target="_blank"
        rel="noopener noreferrer"
      >
        <MapPin size={14} aria-hidden />
      </a>
      {status === "manual" && (
        <input
          type="text"
          readOnly
          aria-label="Copy coordinates manually"
          value={coordinates}
          ref={(input) => input?.select()}
          onBlur={() => setStatus(null)}
        />
      )}
    </span>
  );
}
