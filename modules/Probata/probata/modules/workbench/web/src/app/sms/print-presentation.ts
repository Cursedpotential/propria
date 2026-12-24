import { formatContactDisplay, phonePlatform, usPhoneDisplay } from "@/lib/message-phone-display";
/** Print saved timestamps in the workspace's Eastern calendar zone, without changing the source value. */
const easternPrintDate = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  weekday: "short",
  month: "numeric",
  day: "numeric",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
  hour12: true,
});

export function printTimestamp(value?: string | null): string {
  if (!value) return "Unknown date";
  const timestamp = new Date(value);
  if (!Number.isFinite(timestamp.getTime())) return value;
  const part = Object.fromEntries(easternPrintDate.formatToParts(timestamp).map(({ type, value }) => [type, value]));
  return `${part.weekday} ${part.month}/${part.day}/${part.year} ${part.hour}:${part.minute} ${part.dayPeriod}`;
}

/** A saved snapshot opts into lineage only through its explicit evidence metadata. */
export function evidencePrint(value: boolean | string | null | undefined): boolean {
  return value === true || value === "true";
}
const INTERNAL_LABEL =
  /(?:\b(?:person|identifier|thread|message|record|run|cell|contact|raw_[a-z0-9_]+):[^\s]+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32,})/i;
export function printableLabel(...candidates: (string | null | undefined)[]): string {
  for (const value of candidates) {
    if (!value?.trim() || INTERNAL_LABEL.test(value) || /(?:https?:\/\/|b2:|s3:|[a-z]:\\|\/[^/]+\/)/i.test(value))
      continue;
    return value.trim();
  }
  return "";
}
type ContactValues = {
  platform?: string;
  kind?: string;
  table?: string;
  contact_name?: string;
  sender?: string;
  sender_name?: string;
  sender_number?: string;
  device_line?: string;
  direction?: string;
  recipients?: string[];
  counterpart?: string;
  original_address?: string;
  addresses?: (string | { name?: string; normalized_value?: string })[];
  annotation?: { display_name?: string; contact_name?: string };
};
export function printContactName(message: ContactValues): string {
  return (
    formatContactDisplay(
      printableLabel(
        message.annotation?.display_name,
        message.annotation?.contact_name,
        message.contact_name,
        message.original_address ? undefined : message.sender
      ),
      phonePlatform(message.platform, message.kind, message.table)
    ) || "Unknown contact"
  );
}
export function printPhoneNumbers(message: ContactValues): string {
  const context = phonePlatform(message.platform, message.kind, message.table);
  const addresses = (message.addresses ?? []).map((address) =>
    typeof address === "string" ? address : address.normalized_value
  );
  const values =
    message.original_address && addresses.some(Boolean)
      ? addresses
      : [message.sender_number, message.counterpart, message.sender, ...addresses];

  return [
    ...new Set(
      values.flatMap((value) => {
        const phone = value?.trim() || "";
        const digits = phone.replace(/\D/g, "");
        return /^\+?[\d ().-]+$/.test(phone) &&
          digits.length >= 7 &&
          digits.length <= 15 &&
          (context || phone.startsWith("+") || /[() -]/.test(phone))
          ? [usPhoneDisplay(phone, context)]
          : [];
      })
    ),
  ].join(", ");
}
export function printAttachmentLabel(mime?: string, originalName?: string): string {
  const type = mime?.startsWith("image/")
    ? "Image attachment"
    : mime?.startsWith("audio/")
      ? "Audio attachment"
      : mime?.startsWith("video/")
        ? "Video attachment"
        : "File attachment";
  const name = originalName && !/[\\/]/.test(originalName) ? printableLabel(originalName) : "";
  return name ? `${type}: ${name}` : type;
}

export function printDirection(value?: string | null): "sent" | "received" | "unknown" {
  if (["sent", "outgoing", "out"].includes(value?.toLowerCase() || "")) return "sent";
  if (["received", "incoming", "in"].includes(value?.toLowerCase() || "")) return "received";
  return "unknown";
}

function shownValues(values: (string | undefined)[], context = false): string {
  return [...new Set(values.map((value) => formatContactDisplay(printableLabel(value), context)).filter(Boolean))].join(
    ", "
  );
}
export function printParticipants(message: ContactValues) {
  const direction = printDirection(message.direction);
  const context = phonePlatform(message.platform, message.kind, message.table);
  const senderName =
    direction === "received"
      ? printableLabel(
          message.annotation?.display_name,
          message.annotation?.contact_name,
          message.original_address ? undefined : message.sender_name,
          message.contact_name,
          message.original_address ? undefined : message.sender
        )
      : printableLabel(message.sender_name, message.sender);
  const senderNumbers = printPhoneNumbers({
    platform: message.platform,
    kind: message.kind,
    table: message.table,
    sender_number: message.sender_number,
    sender: message.sender,
    counterpart: direction === "sent" ? message.device_line : undefined,
    original_address: direction === "received" ? message.original_address : undefined,
    addresses: direction === "received" && message.original_address ? message.addresses : undefined,
  });
  const from = shownValues([senderName, senderNumbers], context) || "Unknown sender";
  const recipientValues = [...(message.recipients ?? [])];
  if (direction === "sent") {
    recipientValues.push(
      ...(message.addresses ?? []).flatMap((address) =>
        typeof address === "string"
          ? [address]
          : [address.name, address.normalized_value].filter((value): value is string => !!value)
      )
    );
    if (message.counterpart && !message.original_address) recipientValues.push(message.counterpart);
  } else if (direction === "received" && message.device_line) {
    recipientValues.push(message.device_line);
  }
  return { from, to: shownValues(recipientValues, context) || "Unknown recipient", direction };
}

export function printDateSpan(messages: readonly { date?: string | null }[]): string {
  let first = Infinity;
  let last = -Infinity;
  for (const message of messages) {
    const millis = message.date ? Date.parse(message.date) : NaN;
    if (Number.isFinite(millis)) {
      first = Math.min(first, millis);
      last = Math.max(last, millis);
    }
  }
  if (!Number.isFinite(first)) return "Dates unavailable";
  const dateOnly = (millis: number) =>
    easternPrintDate
      .formatToParts(millis)
      .filter((part) => ["weekday", "month", "day", "year"].includes(part.type))
      .reduce((result, part) => ({ ...result, [part.type]: part.value }), {} as Record<string, string>);
  const label = (millis: number) => {
    const date = dateOnly(millis);
    return `${date.weekday} ${date.month}/${date.day}/${date.year}`;
  };
  const start = label(first);
  const end = label(last);
  return start === end ? start : `${start} - ${end}`;
}

export type PrintImageState = "loaded" | "failed";
export function isPrintableImage(part: { mime?: string; href?: string; streamable?: boolean }): boolean {
  return !!part.href && !!part.streamable && !!part.mime?.startsWith("image/");
}
export function printImageReadiness(expected: readonly string[], settled: Readonly<Record<string, PrintImageState>>) {
  const pending = expected.filter((key) => settled[key] === undefined);
  const failed = expected.filter((key) => settled[key] === "failed");
  return { pending, failed, ready: pending.length === 0 };
}
