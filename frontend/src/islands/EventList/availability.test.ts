import type { EventItem } from "@/types/event";
import { describe, expect, it } from "vitest";
import { EVENT_STATUS, LAST_PLACES_THRESHOLD, availability } from "./availability";

const NOW = new Date("2026-12-21T21:00:00");

function makeEvent(overrides: Partial<EventItem> = {}): EventItem {
  return {
    id: 1,
    title: "Sortie test",
    start: "2026-12-27T08:00:00",
    end: "2026-12-27T17:00:00",
    num_slots: 10,
    num_online_slots: 10,
    registration_open_time: "2026-12-01T08:00:00",
    registration_close_time: "2026-12-26T18:00:00",
    free_slots: 6,
    occupied_slots: 4,
    photo_uri: "/static/img/default/events/event1.svg",
    view_uri: "/collectives/1-sortie-test",
    leaders: [{ id: 1, full_name: "Jean Dupont", avatar_uri: "/static/img/avatar.png" }],
    activity_types: [{ id: "ski", name: "Ski", icon: "ski" }],
    activity_type_names: "Ski",
    event_type: { id: 1, short: "collective", name: "Collective" },
    is_confirmed: true,
    status: EVENT_STATUS.CONFIRMED,
    visibility: 0,
    tags: [],
    has_free_slots: true,
    has_free_waiting_slots: false,
    has_free_online_slots: true,
    formated_datetime_range: "dimanche 27 décembre 2026 | 8h-17h",
    ...overrides,
  };
}

describe("availability", () => {
  it("returns cancelled state without progress bar and overrides all other conditions", () => {
    const result = availability(
      makeEvent({
        status: EVENT_STATUS.CANCELLED,
        num_online_slots: 0,
        registration_open_time: "2026-12-25T08:00:00",
        has_free_slots: false,
        has_free_online_slots: false,
        has_free_waiting_slots: true,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Annulée",
      badgeTone: "danger",
      text: "Sortie annulée",
      tone: "ko",
      barTone: null,
    });
  });

  it("handles string Cancelled status", () => {
    const result = availability(makeEvent({ status: "Cancelled" }), NOW);
    expect(result.badge).toBe("Annulée");
    expect(result.barTone).toBeNull();
  });

  it("returns no online registration without bar and before registration dates", () => {
    const result = availability(
      makeEvent({
        num_online_slots: 0,
        registration_open_time: "2026-12-25T08:00:00",
        registration_close_time: "2026-12-01T08:00:00",
        has_free_slots: false,
        has_free_online_slots: false,
        has_free_waiting_slots: true,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: null,
      badgeTone: null,
      text: "Pas d'inscription en ligne",
      tone: "mute",
      barTone: null,
    });
  });

  it("returns upcoming registration date before close/slot checks", () => {
    const result = availability(
      makeEvent({
        registration_open_time: "2026-12-24T09:00:00",
        registration_close_time: "2026-12-20T09:00:00",
        has_free_slots: false,
        has_free_online_slots: false,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Inscriptions le 24 déc.",
      badgeTone: "info",
      text: "Ouverture le 24 déc.",
      tone: "info",
      barTone: "default",
    });
  });

  it("returns closed registration before slot checks", () => {
    const result = availability(
      makeEvent({
        registration_close_time: "2026-12-20T18:00:00",
        has_free_slots: false,
        has_free_online_slots: false,
        has_free_waiting_slots: true,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Inscriptions closes",
      badgeTone: "neutral",
      text: "Inscriptions closes",
      tone: "mute",
      barTone: "default",
    });
  });

  it("returns waiting list before online-full and full checks", () => {
    const result = availability(
      makeEvent({
        has_free_online_slots: false,
        has_free_waiting_slots: true,
        has_free_slots: true,
        free_slots: 1,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Liste d'attente",
      badgeTone: "warning",
      text: "Complet · liste d'attente",
      tone: "warn",
      barTone: "danger",
    });
  });

  it("returns full online when only non-online slots remain", () => {
    const result = availability(
      makeEvent({
        has_free_online_slots: false,
        has_free_waiting_slots: false,
        has_free_slots: true,
        free_slots: 1,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Complet en ligne",
      badgeTone: "warning",
      text: "Inscription auprès de l'encadrant",
      tone: "warn",
      barTone: "warning",
    });
  });

  it("returns full when no slots and no waiting slots remain", () => {
    const result = availability(
      makeEvent({
        has_free_online_slots: false,
        has_free_waiting_slots: false,
        has_free_slots: false,
        free_slots: 0,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: "Complet",
      badgeTone: "danger",
      text: "Complet",
      tone: "ko",
      barTone: "danger",
    });
  });

  it("returns last places warning at and below threshold with singular/plural grammar", () => {
    expect(availability(makeEvent({ free_slots: LAST_PLACES_THRESHOLD }), NOW)).toEqual({
      badge: "Dernières places",
      badgeTone: "warning",
      text: "2 places",
      tone: "warn",
      barTone: "warning",
    });

    expect(availability(makeEvent({ free_slots: 1 }), NOW)).toEqual({
      badge: "Dernières places",
      badgeTone: "warning",
      text: "1 place",
      tone: "warn",
      barTone: "warning",
    });
  });

  it("returns open availability above threshold without badge", () => {
    expect(availability(makeEvent({ free_slots: LAST_PLACES_THRESHOLD + 1 }), NOW)).toEqual({
      badge: null,
      badgeTone: null,
      text: "3 places",
      tone: "ok",
      barTone: "default",
    });
  });

  it("ignores null or invalid registration timestamps", () => {
    const result = availability(
      makeEvent({
        registration_open_time: null,
        registration_close_time: "not-a-date",
        free_slots: 5,
      }),
      NOW,
    );

    expect(result).toEqual({
      badge: null,
      badgeTone: null,
      text: "5 places",
      tone: "ok",
      barTone: "default",
    });
  });
});
