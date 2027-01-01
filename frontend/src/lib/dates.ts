/**
 * Date helpers that never shift a wall-clock value by the browser's own zone.
 *
 * The API speaks two dialects:
 * - wall-clock strings "YYYY-MM-DDTHH:MM" in an event's or user's IANA zone
 * - UTC instants (ISO strings with an offset)
 * Wall-clock strings are manipulated as calendar dates (UTC arithmetic on Date
 * objects, which has no DST effect). Instants are only formatted with Intl and
 * an explicit zone.
 */

const MS_DAY = 86_400_000;

export function ymdOf(wall: string): string {
  return wall.slice(0, 10);
}

export function timeOf(wall: string): string {
  return wall.slice(11, 16);
}

/** Calendar-date arithmetic on "YYYY-MM-DD". */
export function addDays(ymd: string, days: number): string {
  const [y, m, d] = ymd.split("-").map(Number) as [number, number, number];
  const t = Date.UTC(y, m - 1, d) + days * MS_DAY;
  return new Date(t).toISOString().slice(0, 10);
}

export function addMonths(ymd: string, months: number): string {
  const [y, m, d] = ymd.split("-").map(Number) as [number, number, number];
  const first = new Date(Date.UTC(y, m - 1 + months, 1));
  const lastDay = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate();
  return new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), Math.min(d, lastDay)))
    .toISOString()
    .slice(0, 10);
}

/** Monday of the week containing ymd (weeks start on Monday). */
export function startOfWeek(ymd: string): string {
  const [y, m, d] = ymd.split("-").map(Number) as [number, number, number];
  const dow = (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7; // Mon=0
  return addDays(ymd, -dow);
}

export function startOfMonth(ymd: string): string {
  return `${ymd.slice(0, 8)}01`;
}

/** Six full weeks (42 days) covering the month containing ymd. */
export function monthGrid(ymd: string): string[] {
  const first = startOfMonth(ymd);
  const start = startOfWeek(first);
  return Array.from({ length: 42 }, (_, i) => addDays(start, i));
}

export function weekDays(ymd: string): string[] {
  const start = startOfWeek(ymd);
  return Array.from({ length: 7 }, (_, i) => addDays(start, i));
}

export function formatYmd(ymd: string, options: Intl.DateTimeFormatOptions): string {
  const [y, m, d] = ymd.split("-").map(Number) as [number, number, number];
  return new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" }).format(new Date(Date.UTC(y, m - 1, d)));
}

/** Current wall-clock time in a zone, as "YYYY-MM-DDTHH:MM". */
export function nowWallInZone(tz: string, now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(now);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "00";
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour")}:${get("minute")}`;
}

export function todayYmd(tz: string, now: Date = new Date()): string {
  return ymdOf(nowWallInZone(tz, now));
}

/** Format a UTC instant in a zone, e.g. "10 Jan, 09:00". */
export function formatInstant(iso: string, tz: string, options: Intl.DateTimeFormatOptions = {}): string {
  return new Intl.DateTimeFormat("en-GB", { timeZone: tz, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23", ...options }).format(new Date(iso));
}

export function formatDue(wall: string | null | undefined): string {
  if (!wall) return "No deadline";
  return `${formatYmd(ymdOf(wall), { day: "numeric", month: "short", year: "numeric" })}, ${timeOf(wall)}`;
}

/** Whole-day difference from a wall-clock date to today (negative = past). */
export function dayDelta(ymd: string, today: string): number {
  return Math.round((Date.parse(ymd) - Date.parse(today)) / MS_DAY);
}
