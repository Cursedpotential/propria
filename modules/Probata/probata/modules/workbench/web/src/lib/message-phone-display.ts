/** Display-only NANP formatting. Never transform a social account ID or source key. */
export function phonePlatform(...values: (string | null | undefined)[]): boolean {
  return values.some((value) =>
    /(?:^|[^a-z])(?:sms|mms|imessage|google[ _-]?voice|phone)(?:$|[^a-z])/i.test(value ?? "")
  );
}
export function usPhoneDisplay(value: string, phoneContext = false): string {
  const text = value.trim();
  if (!/^[+\d(). -]+$/.test(text)) return text;
  const digits = text.replace(/\D/g, "");
  const explicitUs = text.startsWith("+1") && digits.length === 11;
  if (text.startsWith("+") && !explicitUs) return text;
  const phonePunctuation = /^(?:1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}$/.test(text);
  if (!(phoneContext || explicitUs || phonePunctuation)) return text;
  if (digits.length === 11 && digits.startsWith("1")) return digits.slice(1);
  if (digits.length === 10) return digits;
  return text;
}
export function formatContactDisplay(value: string, phoneContext = false): string {
  const parts = value.split(",");
  const formatted = parts.map((part) => usPhoneDisplay(part, phoneContext));
  return formatted.some((part, index) => part !== parts[index].trim()) ? formatted.join(", ") : value;
}
