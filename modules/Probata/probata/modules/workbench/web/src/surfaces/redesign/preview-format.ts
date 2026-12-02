const dateTime = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" });

export function displayDate(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "" || value === 0 || value === "0") return "Unknown";
  const date = new Date(typeof value === "string" && /^\d+$/.test(value) ? Number(value) : value);
  return Number.isNaN(date.getTime()) ? "Unknown" : dateTime.format(date);
}

export function countLabel(count: number | undefined, noun: string, unknown = "Unknown") {
  return `${count?.toLocaleString() ?? unknown} ${noun}${count === 1 ? "" : "s"}`;
}
