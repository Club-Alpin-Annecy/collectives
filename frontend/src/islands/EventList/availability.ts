import type { EventItem } from "@/types/event";

export const LAST_PLACES_THRESHOLD = 2;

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

export type AvailabilityBadgeTone = "info" | "warning" | "danger" | "neutral";
export type AvailabilityFooterTone = "ok" | "warn" | "ko" | "info" | "mute";
export type AvailabilityBarTone = "default" | "warning" | "danger" | null;

export interface EventAvailability {
  badge: string | null;
  badgeTone: AvailabilityBadgeTone | null;
  text: string;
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

function formatShortDayMonth(date: Date): string {
  return `${date.getDate()} ${FRENCH_SHORT_MONTHS[date.getMonth()]}`;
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
    return {
      badge: null,
      badgeTone: null,
      text: "Pas d'inscription en ligne",
      tone: "mute",
      barTone: null,
    };
  }

  const openTime = parseOptionalDate(event.registration_open_time);
  if (openTime && now.getTime() < openTime.getTime()) {
    const label = formatShortDayMonth(openTime);
    return {
      badge: `Inscriptions le ${label}`,
      badgeTone: "info",
      text: `Ouverture le ${label}`,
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
    const unit = event.free_slots > 1 ? "places" : "place";
    return {
      badge: "Dernières places",
      badgeTone: "warning",
      text: `${event.free_slots} ${unit}`,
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
