export function recordedXY(row: unknown, edge?: "start" | "end"): [number, number] | undefined;
export function pointText(xy?: readonly number[] | null): string | undefined;
export function mapUrl(text?: string): string | undefined;
export function usDate(value?: string | null): string;
export function shortDay(value?: string | null): string;
export function time12(value?: string | null, start?: string): string;
export function usStamp(value: string): string;
export function compactAddress(value?: string | null): string;
