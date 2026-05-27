function pad2(value: number) {
  return String(value).padStart(2, "0");
}

export function localDateString(date = new Date()) {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

export function utcDateString(date: Date) {
  return date.toISOString().slice(0, 10);
}

export function validDate(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(date.valueOf()) || utcDateString(date) !== value ? null : value;
}

export function validMonth(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}$/.test(value)) return null;
  const date = new Date(`${value}-01T00:00:00Z`);
  return Number.isNaN(date.valueOf()) || utcDateString(date).slice(0, 7) !== value ? null : value;
}

export function shiftMonth(monthAnchor: string, offset: number) {
  const [year, month] = monthAnchor.split("-").map(Number);
  return utcDateString(new Date(Date.UTC(year, month - 1 + offset, 1))).slice(0, 7);
}

export function formatMonth(monthAnchor: string) {
  return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" }).format(
    new Date(`${monthAnchor}-01T00:00:00Z`),
  );
}

export function formatLongDate(date: string) {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${date}T00:00:00Z`));
}
