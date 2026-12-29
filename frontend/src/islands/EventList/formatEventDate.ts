export const DATE_RANGE_SEPARATOR = " → ";

export const FRENCH_SHORT_MONTHS = [
  "janv.",
  "févr.",
  "mars",
  "avr.",
  "mai",
  "juin",
  "juil.",
  "août",
  "sept.",
  "oct.",
  "nov.",
  "déc.",
] as const;

const ONE_DAY_MS = 24 * 60 * 60 * 1000;
const FRENCH_SHORT_DAYS = ["Dim.", "Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam."] as const;

export function formatTime(date: Date): string {
  const minutes = date.getMinutes();
  return minutes === 0
    ? `${date.getHours()}h`
    : `${date.getHours()}h${String(minutes).padStart(2, "0")}`;
}

export function isMidnight(date: Date): boolean {
  return date.getHours() === 0 && date.getMinutes() === 0;
}

function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

/**
 * Date label of an event card, which already sits under a day heading.
 * Same day or shorter than 24 h: time only ("18h – 22h").
 * Multi-day: short dates without year ("Sam. 3 → dim. 4 janv.").
 */
export function formatEventCardDate(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return "";
  }

  const sameDay = isSameDay(start, end);
  if (sameDay || end.getTime() - start.getTime() < ONE_DAY_MS) {
    if (sameDay && isMidnight(start) && start.getTime() === end.getTime()) {
      return "";
    }
    return start.getTime() === end.getTime()
      ? formatTime(start)
      : `${formatTime(start)} – ${formatTime(end)}`;
  }

  const startDay = FRENCH_SHORT_DAYS[start.getDay()];
  const endDay = FRENCH_SHORT_DAYS[end.getDay()].toLowerCase();
  const sameMonth =
    start.getFullYear() === end.getFullYear() && start.getMonth() === end.getMonth();
  const startLabel = sameMonth
    ? `${startDay} ${start.getDate()}`
    : `${startDay} ${start.getDate()} ${FRENCH_SHORT_MONTHS[start.getMonth()]}`;
  const endLabel = `${endDay} ${end.getDate()} ${FRENCH_SHORT_MONTHS[end.getMonth()]}`;
  return `${startLabel}${DATE_RANGE_SEPARATOR}${endLabel}`;
}
