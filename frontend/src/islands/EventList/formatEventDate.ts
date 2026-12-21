export const DATE_RANGE_SEPARATOR = " → ";

const SHORT_DATE = new Intl.DateTimeFormat("fr-FR", {
  weekday: "short",
  day: "numeric",
  month: "short",
});

function formatTime(date: Date): string {
  const minutes = date.getMinutes();
  return minutes === 0
    ? `${date.getHours()}h`
    : `${date.getHours()}h${String(minutes).padStart(2, "0")}`;
}

function isMidnight(date: Date): boolean {
  return date.getHours() === 0 && date.getMinutes() === 0;
}

function isSameDay(a: Date, b: Date): boolean {
  return a.toDateString() === b.toDateString();
}

/**
 * Date label of an event card, which already sits under a day heading.
 * Single day: time only ("8h-17h"). Several days: short dates without year.
 */
export function formatEventCardDate(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return "";
  }

  if (isSameDay(start, end)) {
    if (isMidnight(start)) {
      return "";
    }
    return start.getTime() === end.getTime()
      ? formatTime(start)
      : `${formatTime(start)}-${formatTime(end)}`;
  }

  const startLabel = isMidnight(start)
    ? SHORT_DATE.format(start)
    : `${SHORT_DATE.format(start)} ${formatTime(start)}`;
  const endLabel = isMidnight(end)
    ? SHORT_DATE.format(end)
    : `${SHORT_DATE.format(end)} ${formatTime(end)}`;
  return `${startLabel}${DATE_RANGE_SEPARATOR}${endLabel}`;
}
