import { useMemo, useRef } from "react";
import DOMPurify from "dompurify";

interface PackagePath {
  member: string;
  entry: string;
}
interface PackageFile extends PackagePath {
  path: string;
  kind: string;
}

/** Resolve a browser-relative path without leaving the current archive, or escaping the loose-file root.
 * Lookups never fall back to a basename or borrow from another representation of an export. */
function relativePath(value: string, current: PackagePath) {
  const ref = value.trim();
  if (!ref || /^(?:[a-z][a-z\d+.-]*:|\/)/i.test(ref)) return null;
  const hash = ref.indexOf("#");
  const fragment = hash < 0 ? "" : ref.slice(hash + 1);
  const encoded = (hash < 0 ? ref : ref.slice(0, hash)).split("?")[0];
  const base = current.entry || current.member;
  const parts = base.split("/").slice(0, -1);
  let name: string, anchor: string;
  try {
    name = decodeURIComponent(encoded);
    anchor = decodeURIComponent(fragment);
  } catch {
    return null;
  }
  if (/^[/:]|\\/.test(name) || [...name].some((ch) => ch.charCodeAt(0) < 32 || ch.charCodeAt(0) === 127)) return null;
  for (const part of name.split("/")) {
    if (!part || part === ".") continue;
    if (part === "..") {
      if (!parts.length) return null;
      parts.pop();
    } else parts.push(part);
  }
  const path = name ? parts.join("/") : base;
  return { path, anchor, samePage: path === base };
}

const APP_STYLE =
  "body{overflow-wrap:anywhere}img,video{max-width:100%;height:auto}a[data-package-link]{cursor:pointer}a[aria-disabled=true]{color:#555;text-decoration:none}small[data-preview-note]{font:inherit;color:#555}";
const mediaAttrs = { IMG: ["src"], AUDIO: ["src"], VIDEO: ["src", "poster"], SOURCE: ["src"] } as const;

/** The HTML comes from an untrusted export. Interactions run in the Workbench parent, never in the document.
 * The frame deliberately has same-origin access but no script, form, popup, or top-navigation permissions.
 * DOMPurify and an initial restrictive CSP keep external loads and active content out of the preview. */
export function PackageHtmlPreview<T extends PackageFile>({
  html,
  file,
  title,
  entries,
  incomplete,
  excluded,
  rawUrl,
  onOpen,
  anchor,
}: {
  html: string;
  file: T;
  title: string;
  entries: readonly T[];
  incomplete: boolean;
  excluded: ReadonlySet<string>;
  rawUrl: (member: string, entry: string) => string;
  onOpen: (file: T, anchor: string) => void;
  anchor: string;
}) {
  const frame = useRef<HTMLIFrameElement>(null);
  const view = useMemo(() => {
    const paths = new Map<string, T>();
    for (const target of entries) {
      if (file.entry ? target.member === file.member && target.entry : !target.entry) {
        paths.set(target.entry || target.member, target);
      }
    }
    const links: Array<{ target: T; anchor: string }> = [];
    const content = document.createElement("template");
    content.innerHTML = html;
    const fragment = DOMPurify.sanitize(content.content, {
      RETURN_DOM_FRAGMENT: true,
      ALLOW_DATA_ATTR: false,
      ALLOW_ARIA_ATTR: false,
      FORBID_TAGS: [
        "base",
        "meta",
        "link",
        "form",
        "input",
        "select",
        "textarea",
        "button",
        "iframe",
        "frame",
        "object",
        "embed",
        "svg",
        "math",
      ],
      FORBID_ATTR: ["srcset", "target", "ping", "download", "action", "formaction", "background", "autoplay"],
    });
    const raw = new URL(rawUrl(file.member, file.entry), document.baseURI);
    const resource = raw.origin === window.location.origin ? raw.origin + raw.pathname : "";
    const resolve = (value: string) => {
      const ref = relativePath(value, file);
      const target = ref && (ref.samePage ? file : paths.get(ref.path));
      const reason = !ref
        ? "Outside package"
        : target && excluded.has(target.member)
          ? "Not included in this proposal"
          : !target
            ? incomplete
              ? "Not verified in this listing"
              : "Not in this package"
            : "";
      return { ref, target, reason };
    };
    for (const element of fragment.querySelectorAll("a, area")) {
      const href = element.getAttribute("href");
      element.removeAttribute("href");
      if (!href) continue;
      const { ref, target, reason } = resolve(href);
      if (reason || !ref || !target) {
        element.setAttribute("aria-disabled", "true");
        const note = document.createElement("small");
        note.dataset.previewNote = "";
        note.textContent = ` (${reason})`;
        element.after(note);
        continue;
      }
      element.setAttribute("href", "#"); // The parent resolves the vetted target; no raw href is navigable.
      element.setAttribute("data-package-link", String(links.length));
      links.push({ target, anchor: ref.anchor });
    }
    for (const element of fragment.querySelectorAll("[src], [poster]")) {
      for (const attr of ["src", "poster"] as const) {
        const value = element.getAttribute(attr);
        element.removeAttribute(attr);
        if (!value || !resource || !Object.hasOwn(mediaAttrs, element.tagName)) continue;
        const allowed: readonly string[] = mediaAttrs[element.tagName as keyof typeof mediaAttrs];
        if (!allowed.includes(attr)) continue;
        const { target, reason } = resolve(value);
        if (target && !reason && ["image", "audio", "video"].includes(target.kind)) {
          element.setAttribute(attr, rawUrl(target.member, target.entry));
        } else if (element.tagName === "IMG" && reason) {
          element.setAttribute("alt", [element.getAttribute("alt"), reason].filter(Boolean).join(" — "));
        }
      }
    }
    // Sanitized markup is serialized from an inert tree; only this package's existing raw route may load media.
    const body = document.createElement("template");
    body.content.append(fragment);
    const csp = `default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'unsafe-inline'; img-src ${resource || "'none'"}; media-src ${resource || "'none'"}`;
    return {
      links,
      document: `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${csp}"><meta name="viewport" content="width=device-width, initial-scale=1"><style>${APP_STYLE}</style></head><body>${body.innerHTML}</body></html>`,
    };
  }, [html, file, entries, incomplete, excluded, rawUrl]);

  return (
    <iframe
      ref={frame}
      className="pv-frame pv-html"
      sandbox="allow-same-origin"
      srcDoc={view.document}
      title={title}
      onLoad={() => {
        const doc = frame.current?.contentDocument;
        if (!doc) return;
        const jump = (name: string) => {
          if (name) (doc.getElementById(name) ?? doc.getElementsByName(name)[0])?.scrollIntoView();
        };
        jump(anchor);
        doc.onclick = (event) => {
          const element = (event.target as Element | null)?.closest?.("[data-package-link]");
          if (!element) return;
          event.preventDefault();
          const next = view.links[Number(element.getAttribute("data-package-link"))];
          if (!next) return;
          if (next.target === file && next.anchor) jump(next.anchor);
          else onOpen(next.target, next.anchor);
        };
        doc.onauxclick = (event) => {
          if ((event.target as Element | null)?.closest?.("[data-package-link]")) event.preventDefault();
        };
      }}
    />
  );
}
