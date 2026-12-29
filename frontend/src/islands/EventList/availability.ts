import { FRENCH_SHORT_MONTHS, formatTime, isMidnight } from "@/islands/EventList/formatEventDate";
import type { EventItem } from "@/types/event";

export const LAST_PLACES_THRESHOLD = 2;
const MS_PER_DAY = 24 * 60 * 60 * 1000;

export const EVENT_STATUS = {
  CONFIRMED: 0,
  PENDING: 1,
  CANCELLED: 2,
} as const;

export const EVENT_VISIBILITY = {
  LICENSED: 0,
  ACTIVITY: 1,
  EXTERNAL: 2,
} as const;

export const EVENT_VISIBILITY_LABELS: Partial<Record<number, string>> = {
  [EVENT_VISIBILITY.ACTIVITY]: "Interne",
  [EVENT_VISIBILITY.EXTERNAL]: "Grand public",
};

export type AvailabilityBadgeTone = "info" | "warning" | "danger" | "neutral";
export type AvailabilityFooterTone = "ok" | "warn" | "ko" | "info" | "mute";
export type AvailabilityBarTone = "default" | "warning" | "danger" | "neutral" | null;

export interface EventAvailability {
  badge: string | null;
  badgeTone: AvailabilityBadgeTone | null;
  text: string;
  /** Footer label on phones, where the badges and the bar are hidden, when it differs. */
  phoneText?: string;
  tone: AvailabilityFooterTone;
  barTone: AvailabilityBarTone;
}

export function isEventCancelled(status: number | string): boolean {
  return status === EVENT_STATUS.CANCELLED || status === "Cancelled";
}

export function isEventPending(status: number | string): boolean {
  return status === EVENT_STATUS.PENDING || status === "Pending";
}

function parseOptionalDate(value: string | null | undefined): Date | null {
  if (!value) {
    return null;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

const NO_ONLINE_REGISTRATION = "Pas d'inscription en ligne";

function placesLabel(count: number): string {
  return `${count} ${count > 1 ? "places" : "place"}`;
}

/** Events whose leaders register people themselves: how full they are, in neutral tones. */
function offlineAvailability(event: EventItem): EventAvailability {
  const badge = { badge: NO_ONLINE_REGISTRATION, badgeTone: "neutral", tone: "mute" } as const;
  if (event.num_slots <= 0) {
    return { ...badge, text: NO_ONLINE_REGISTRATION, barTone: null };
  }
  return {
    ...badge,
    text: event.free_slots > 0 ? placesLabel(event.free_slots) : "Complet",
    phoneText: NO_ONLINE_REGISTRATION,
    barTone: "neutral",
  };
}

function formatShortDayMonth(date: Date): string {
  return `${date.getDate()} ${FRENCH_SHORT_MONTHS[date.getMonth()]}`;
}

/** Number of calendar days from `from` to `to` in local time, whatever the clock changes. */
function calendarDaysBetween(from: Date, to: Date): number {
  const dayStamp = (date: Date) => Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
  return (dayStamp(to) - dayStamp(from)) / MS_PER_DAY;
}

/**
 * Badge and footer label of registrations not open yet: the date from two days ahead,
 * the hour on the day before and on the day itself. A midnight opening has no hour.
 */
function openingLabels(openTime: Date, now: Date): { badge: string; text: string } {
  // Non-breaking spaces: a wrapped footer keeps the date or the day and hour on one line
  const unbreakable = (label: string) => label.replaceAll(" ", "\u00a0");
  const days = calendarDaysBetween(now, openTime);
  if (days >= 2) {
    const date = formatShortDayMonth(openTime);
    return { badge: `Inscriptions le ${date}`, text: `Ouverture le ${unbreakable(date)}` };
  }
  const day = days === 1 ? "demain" : "aujourd'hui";
  const moment = isMidnight(openTime) ? day : `${day} à ${formatTime(openTime)}`;
  return { badge: `Ouvre ${moment}`, text: `Ouvre ${unbreakable(moment)}` };
}

/**
 * Derive badge, footer label, text tone and progress bar tone from EventSchema fields.
 * Rules are evaluated in priority order: first matching condition wins.
 */
export function availability(event: EventItem, now: Date = new Date()): EventAvailability {
  if (isEventCancelled(event.status)) {
    return {
      badge: "Annulée",
      badgeTone: "danger",
      text: "Sortie annulée",
      tone: "ko",
      barTone: null,
    };
  }

  if (event.num_online_slots === 0) {
    return offlineAvailability(event);
  }

  const openTime = parseOptionalDate(event.registration_open_time);
  if (openTime && now.getTime() < openTime.getTime()) {
    const { badge, text } = openingLabels(openTime, now);
    return {
      badge,
      badgeTone: "info",
      text,
      tone: "info",
      barTone: "default",
    };
  }

  const closeTime = parseOptionalDate(event.registration_close_time);
  if (closeTime && now.getTime() > closeTime.getTime()) {
    return {
      badge: "Inscriptions closes",
      badgeTone: "neutral",
      text: "Inscriptions closes",
      tone: "mute",
      barTone: "default",
    };
  }

  if (!event.has_free_online_slots && event.has_free_waiting_slots) {
    return {
      badge: "Liste d'attente",
      badgeTone: "warning",
      text: "Complet · liste d'attente",
      tone: "warn",
      barTone: "danger",
    };
  }

  if (!event.has_free_online_slots && event.has_free_slots) {
    return {
      badge: "Complet en ligne",
      badgeTone: "warning",
      text: "Inscription auprès de l'encadrant",
      tone: "warn",
      barTone: "warning",
    };
  }

  if (!event.has_free_slots) {
    return {
      badge: "Complet",
      badgeTone: "danger",
      text: "Complet",
      tone: "ko",
      barTone: "danger",
    };
  }

  if (event.free_slots <= LAST_PLACES_THRESHOLD) {
    return {
      badge: "Dernières places",
      badgeTone: "warning",
      text: placesLabel(event.free_slots),
      tone: "warn",
      barTone: "warning",
    };
  }

  return {
    badge: null,
    badgeTone: null,
    text: `${event.free_slots} places`,
    tone: "ok",
    barTone: "default",
  };
}
