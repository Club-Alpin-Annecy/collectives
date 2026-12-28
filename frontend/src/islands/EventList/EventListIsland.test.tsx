import * as eventsApi from "@/api/events";
import {
  normalizeSavedActivities,
  pruneUnknownOptions,
} from "@/islands/EventList/EventListFilters";
import EventListIsland, {
  formatEventGroupDate,
  groupEventsByDate,
  keepDayHeadingInView,
} from "@/islands/EventList/EventListIsland";
import { registerFrenchLocale } from "@/locale/fr";
import type { ActivityGroup, EventItem, EventListProps } from "@/types/event";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { PrimeReactProvider } from "primereact/api";
import { beforeEach, describe, expect, it, vi } from "vitest";

registerFrenchLocale();

const sampleEvent: EventItem = {
  id: 42,
  title: "Traversée des Aravis",
  start: "2026-11-15T08:00:00",
  end: "2026-11-15T17:00:00",
  num_slots: 8,
  num_online_slots: 8,
  free_slots: 2,
  occupied_slots: 6,
  photo_uri: "/static/img/default/events/event1.svg",
  view_uri: "/collectives/42-traversee-des-aravis",
  leaders: [{ id: 1, full_name: "Jean Dupont", avatar_uri: "/static/img/avatar.png" }],
  activity_types: [{ id: "alpinisme", name: "Alpinisme", icon: "alpinisme" }],
  activity_type_names: "Alpinisme",
  event_type: { id: 1, short: "collective", name: "Collective" },
  is_confirmed: true,
  status: 0,
  visibility: 0,
  tags: [{ short: "rando_cool", name: "Rando Cool" }],
  has_free_slots: true,
  has_free_waiting_slots: false,
  has_free_online_slots: true,
  formated_datetime_range: "dimanche 15 novembre 2026 | 8h-17h",
};

const sampleProps: EventListProps = {
  activityGroups: [
    {
      kind: "Regular",
      label: "Activités",
      items: [{ id: "alpinisme", name: "Alpinisme", icon: "alpinisme" }],
    },
  ],
  eventTypes: [{ id: "collective", name: "Collective" }],
  eventTags: [{ id: "rando_cool", name: "Rando Cool" }],
  eventStatusLabels: {
    "0": "Confirmée",
    "1": "En attente",
    "2": "Annulée",
  },
  isAuthenticated: true,
  siteParams: {
    coverLogo: "/static/caf/logo.png",
    bannerMessage: "<p>Bienvenue sur Collectives</p>",
  },
  initialActivity: null,
};

describe("EventListIsland", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it.each([
    ["stuck", -500, 1],
    ["at rest", 200, 0],
  ])("scrolls back to the day of a folded heading only when it is %s", (_, dayTop, scrolls) => {
    const day = document.createElement("div");
    day.innerHTML = '<div class="p-accordion-header" style="top: 78px"><a>samedi</a></div>';
    document.body.append(day);
    vi.spyOn(day, "getBoundingClientRect").mockReturnValue({ top: dayTop } as DOMRect);
    const scrollBy = vi.spyOn(window, "scrollBy").mockImplementation(() => {});

    keepDayHeadingInView(day.querySelector("a") as Element);

    expect(scrollBy).toHaveBeenCalledTimes(scrolls);
    if (scrolls) {
      expect(scrollBy).toHaveBeenCalledWith({ top: dayTop - 78, behavior: "instant" });
    }
    day.remove();
  });

  it("formats French group dates and groups events by date", () => {
    expect(formatEventGroupDate("2026-11-01T08:00:00")).toBe("dimanche 1er novembre 2026");
    expect(formatEventGroupDate("2026-11-15T08:00:00")).toBe("dimanche 15 novembre 2026");

    const grouped = groupEventsByDate([sampleEvent]);
    expect(Object.keys(grouped)).toEqual(["dimanche 15 novembre 2026"]);
    expect(grouped["dimanche 15 novembre 2026"]).toHaveLength(1);
  });

  it("fetches and renders events, banner, and expands filters", async () => {
    const getEventsSpy = vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    expect(screen.getByText("Bienvenue sur Collectives")).toBeDefined();

    await waitFor(() => {
      expect(screen.getByText("Traversée des Aravis")).toBeDefined();
    });

    expect(screen.getByText("Jean Dupont")).toBeDefined();
    expect(screen.getByText("6/8")).toBeDefined();
    expect(getEventsSpy).toHaveBeenCalledTimes(1);

    expect(screen.getByPlaceholderText("Rechercher par titre…")).toBeDefined();

    const toggleButton = screen.getByRole("button", { name: "Filtres avancés" });
    expect(toggleButton.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(toggleButton);

    expect(toggleButton.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("Type d'événement")).toBeDefined();
    expect(screen.getByText("Labels")).toBeDefined();
    expect(screen.getByLabelText("À partir du")).toBeDefined();
    expect(screen.getByLabelText("Encadrant")).toBeDefined();

    const cancelledSwitch = screen.getByRole("switch", { name: "Afficher les sorties annulées" });
    expect(cancelledSwitch.getAttribute("aria-checked")).toBe("false");
    expect(screen.queryByText("Tout effacer")).toBeNull();

    fireEvent.click(cancelledSwitch);

    expect(cancelledSwitch.getAttribute("aria-checked")).toBe("true");
    expect(screen.getByText("Tout effacer")).toBeDefined();

    // Collapsing with an active advanced filter shows the badge and removable active chip strip
    fireEvent.click(toggleButton);
    expect(toggleButton.getAttribute("aria-expanded")).toBe("false");
    expect(toggleButton.textContent).toBe("Filtres avancés1 filtre(s) masqué(s) actif(s)");
    expect(screen.getByText("Sorties annulées incluses")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: /Tout effacer/ }));
    expect(screen.queryByText("Sorties annulées incluses")).toBeNull();
    expect(toggleButton.textContent).toBe("Filtres avancés");
  });

  it("sends a single request once the user stops typing a title", async () => {
    const getEvents = vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );
    await waitFor(() => expect(getEvents).toHaveBeenCalledTimes(1));

    const input = screen.getByPlaceholderText("Rechercher par titre…");
    fireEvent.change(input, { target: { value: "ar" } });
    fireEvent.change(input, { target: { value: "arav" } });
    expect(getEvents).toHaveBeenCalledTimes(1);

    await waitFor(() => expect(getEvents).toHaveBeenCalledTimes(2));
    expect(getEvents.mock.calls[1][1].title).toBe("arav");
  });

  it("gives the event photo an accessible name", async () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    expect(await screen.findByAltText("Traversée des Aravis")).toBeDefined();
  });

  it("renders card badges, leader overflow, capped tags, and cancelled state without bar", async () => {
    const richEvent: EventItem = {
      ...sampleEvent,
      id: 101,
      title: "Grande course",
      status: 1,
      is_confirmed: false,
      visibility: 1,
      free_slots: 2,
      occupied_slots: 6,
      leaders: [
        { id: 1, full_name: "Alice Martin", avatar_uri: "/static/img/a.png" },
        { id: 2, full_name: "Bob Leroy", avatar_uri: "/static/img/b.png" },
        { id: 3, full_name: "Chloé Durand", avatar_uri: "/static/img/c.png" },
      ],
      tags: [
        { short: "tag_1", name: "Tag 1" },
        { short: "tag_2", name: "Tag 2" },
        { short: "tag_3", name: "Tag 3" },
        { short: "tag_4", name: "Tag 4" },
      ],
    };
    const cancelledEvent: EventItem = {
      ...sampleEvent,
      id: 102,
      title: "Sortie annulée test",
      status: 2,
      is_confirmed: false,
      visibility: 2,
      num_online_slots: 8,
    };

    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [richEvent, cancelledEvent],
      last_page: 1,
      total: 2,
    });

    const { container } = render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    const richCard = await waitFor(() => {
      const el = container.querySelector('[data-event-id="101"]');
      expect(el).not.toBeNull();
      return el as HTMLElement;
    });

    expect(richCard.getAttribute("href")).toBe(richEvent.view_uri);
    expect(richCard.querySelector(".event-card-photo-img")).not.toBeNull();
    expect(richCard.textContent).toContain("À valider");
    expect(richCard.textContent).toContain("Dernières places");
    expect(richCard.textContent).toContain("Interne");
    expect(richCard.textContent).toContain("8h – 17h");
    expect(richCard.querySelector(".event-card-when svg")).not.toBeNull();
    expect(richCard.textContent).toContain("Alice Martin");
    expect(richCard.textContent).not.toContain("Bob Leroy");
    expect(richCard.querySelector(".event-card-leader .event-card-muted")?.textContent).toBe("+2");
    expect(richCard.textContent).toContain("Tag 1");
    expect(richCard.textContent).toContain("Tag 2");
    expect(richCard.textContent).not.toContain("Tag 3");
    expect(richCard.querySelector(".event-card-tags")?.textContent).toBe("Tag 1Tag 2+2");
    expect(richCard.querySelector(".event-card-bar")).not.toBeNull();

    const cancelledCard = container.querySelector('[data-event-id="102"]') as HTMLElement;
    expect(cancelledCard.className).toContain("event-card--cancelled");
    expect(cancelledCard.textContent).toContain("Annulée");
    expect(cancelledCard.textContent).toContain("Grand public");
    expect(cancelledCard.textContent).toContain("Sortie annulée");
    expect(cancelledCard.querySelector(".event-card-bar")).toBeNull();
  });

  it("defaults to card mode and switches to legacy list mode with persistence", async () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    const { container, unmount } = render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    await waitFor(() => {
      expect(container.querySelector(".event-card-grid")).not.toBeNull();
    });

    const cardsBtn = screen.getByRole("button", { name: "Cartes" });
    const listBtn = screen.getByRole("button", { name: "Liste" });
    expect(cardsBtn.getAttribute("aria-pressed")).toBe("true");
    expect(listBtn.getAttribute("aria-pressed")).toBe("false");

    fireEvent.click(listBtn);

    expect(listBtn.getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector(".collectives-list--legacy")).not.toBeNull();
    expect(container.querySelector(".event-card-grid")).toBeNull();
    expect(window.localStorage.getItem("eventlist-view-mode")).toBe("list");

    // Remounting preserves legacy list mode from localStorage
    unmount();
    const remount = render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    await waitFor(() => {
      expect(remount.container.querySelector(".collectives-list--legacy")).not.toBeNull();
    });
    expect(remount.container.querySelector(".event-card-grid")).toBeNull();
  });

  it("filters by activity, shows the choice and saves it", async () => {
    const getEvents = vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    const trigger = screen.getByRole("button", {
      name: "Filtrer par activité : Toutes activités",
    });
    fireEvent.click(trigger);
    fireEvent.click(await screen.findByLabelText("Alpinisme"));

    expect(trigger.getAttribute("aria-label")).toBe("Filtrer par activité : Alpinisme");
    await waitFor(() => expect(getEvents.mock.calls.at(-1)?.[1].activities).toEqual(["alpinisme"]));
    const saved = JSON.parse(window.localStorage.getItem("eventlist-filters") ?? "{}");
    expect(saved.activities).toEqual(["alpinisme"]);

    fireEvent.click(screen.getByRole("button", { name: "Retirer Alpinisme" }));
    await waitFor(() => expect(getEvents.mock.calls.at(-1)?.[1].activities).toEqual([]));
  });

  it("drops the saved filters that no longer exist and expands the old services one", () => {
    const groups: ActivityGroup[] = [
      ...sampleProps.activityGroups,
      {
        kind: "Service",
        label: "Services",
        items: [
          { id: "local", name: "Local", icon: "local" },
          { id: "refuge", name: "Refuge", icon: "refuge" },
        ],
      },
    ];
    expect(normalizeSavedActivities(["__services", "gone", "alpinisme"], groups)).toEqual([
      "local",
      "refuge",
      "alpinisme",
    ]);
    expect(pruneUnknownOptions(["gone", "collective"], sampleProps.eventTypes)).toEqual([
      "collective",
    ]);
  });

  it("opens the advanced filters in a drawer on phones", () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({ data: [], total: 0, last_page: 0 });
    vi.stubGlobal(
      "matchMedia",
      vi.fn((query: string) => ({ matches: query === "(max-width: 700px)" })),
    );

    render(<EventListIsland {...sampleProps} />);
    fireEvent.click(screen.getByRole("button", { name: "Filtres avancés" }));

    const drawer = screen.getByRole("dialog", { name: "Filtres avancés" });
    fireEvent.click(within(drawer).getByRole("switch", { name: "Afficher les sorties annulées" }));
    fireEvent.click(within(drawer).getByRole("button", { name: "Voir les sorties" }));

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText("Sorties annulées incluses")).toBeDefined();
    vi.unstubAllGlobals();
  });

  it("scrolls to events when paginator page changes", async () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 3,
      total: 75,
    });

    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Traversée des Aravis")).toBeDefined();
    });

    scrollIntoViewMock.mockClear();

    const page2Button = screen.getByRole("button", { name: "Page 2" });
    fireEvent.click(page2Button);

    await waitFor(() => {
      expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: "smooth" });
    });
  });

  it("keeps the last event anchored and opens new day tabs when page size increases", async () => {
    const firstPageEvents: EventItem[] = [
      { ...sampleEvent, id: 1, title: "Sortie jour 1", start: "2026-11-15T08:00:00" },
      { ...sampleEvent, id: 2, title: "Sortie jour 2", start: "2026-11-16T08:00:00" },
    ];
    const expandedPageEvents: EventItem[] = [
      ...firstPageEvents,
      { ...sampleEvent, id: 3, title: "Sortie jour 3", start: "2026-11-17T08:00:00" },
    ];

    vi.spyOn(eventsApi, "getEvents").mockImplementation(async ({ pageSize }) => ({
      data: pageSize === 50 ? expandedPageEvents : firstPageEvents,
      last_page: pageSize === 50 ? 1 : 2,
      total: 3,
    }));

    const scrollIntoViewMock = vi.fn();
    const scrollByMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;
    window.scrollBy = scrollByMock;

    const { container } = render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    const anchorCard = await waitFor(() => {
      const el = container.querySelector('[data-event-id="2"]');
      expect(el).not.toBeNull();
      return el as HTMLElement;
    });
    expect(anchorCard).not.toBeNull();

    // Simulate anchor card sitting 400px from top before changing page size;
    // after loading the new page, pretend it shifted down to 460px.
    let simulatedTop = 400;
    const origGetRect = HTMLElement.prototype.getBoundingClientRect;
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (
      this: HTMLElement,
    ) {
      if (this.getAttribute("data-event-id") === "2") {
        return {
          top: simulatedTop,
          bottom: simulatedTop + 300,
          left: 0,
          right: 300,
          width: 300,
          height: 300,
          x: 0,
          y: simulatedTop,
          toJSON: () => ({}),
        };
      }
      return origGetRect.call(this);
    });

    scrollIntoViewMock.mockClear();
    scrollByMock.mockClear();

    const rowsDropdown = container.querySelector(".p-paginator .p-dropdown") as HTMLElement;
    fireEvent.click(rowsDropdown);
    const option50 = await screen.findByRole("option", { name: "50", hidden: true });
    simulatedTop = 400;
    fireEvent.click(option50);
    // Simulate layout shift once the expanded payload renders
    simulatedTop = 460;

    await waitFor(() => {
      expect(screen.getByText("Sortie jour 3")).toBeDefined();
    });

    // Anchor event stays in place instead of scrolling back to the top of the list
    expect(scrollByMock).toHaveBeenCalledWith(0, 60);
    expect(scrollIntoViewMock).not.toHaveBeenCalledWith({ behavior: "smooth" });
    // Newly added day tab is expanded
    const headers = Array.from(container.querySelectorAll(".p-accordionheader"));
    expect(headers).toHaveLength(3);
    for (const header of headers) {
      expect(header.getAttribute("aria-expanded")).toBe("true");
    }
  });

  it("portals date picker to document.body with French button bar actions", async () => {
    const getEventsSpy = vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Traversée des Aravis")).toBeDefined();
    });

    fireEvent.click(screen.getByRole("button", { name: "Filtres avancés" }));

    const dateInput = screen.getByPlaceholderText("Aujourd'hui");
    expect(dateInput.closest("label")).toBeNull();

    fireEvent.focus(dateInput);
    fireEvent.click(dateInput);

    let datepicker: Element | null = null;
    await waitFor(() => {
      datepicker = document.querySelector(".p-datepicker");
      expect(datepicker).not.toBeNull();
      expect(datepicker?.parentElement).toBe(document.body);
      expect(datepicker?.classList.contains("ui-datepicker__panel")).toBe(true);
    });
    // jsdom has no layout engine (offsetParent is always null), so PrimeReact's
    // DomHandler.getHiddenElementDimensions leaves inline display: none on the overlay.
    const todayBtn = screen.getByRole("button", { name: "Aujourd'hui", hidden: true });
    const clearBtn = screen.getByRole("button", { name: "Effacer", hidden: true });
    expect(todayBtn).toBeDefined();
    expect(clearBtn).toBeDefined();

    getEventsSpy.mockClear();
    fireEvent.click(todayBtn);

    await waitFor(() => {
      expect(getEventsSpy).toHaveBeenCalled();
      const lastFilters = getEventsSpy.mock.calls.at(-1)?.[1];
      expect(lastFilters?.date).toBeInstanceOf(Date);
    });

    fireEvent.focus(dateInput);
    fireEvent.click(dateInput);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Effacer", hidden: true })).toBeDefined();
    });

    getEventsSpy.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Effacer", hidden: true }));

    await waitFor(() => {
      expect(getEventsSpy).toHaveBeenCalled();
      const lastFilters = getEventsSpy.mock.calls.at(-1)?.[1];
      expect(lastFilters?.date).toBeNull();
    });
  });

  it("does not scroll on load", () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({ data: [], total: 0, last_page: 0 });
    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    render(<EventListIsland {...sampleProps} />);

    expect(scrollIntoViewMock).not.toHaveBeenCalled();
  });

  it("adds the parallax cover scroll listener and removes it on unmount", () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({ data: [], total: 0, last_page: 0 });
    const addSpy = vi.spyOn(window, "addEventListener");
    const removeSpy = vi.spyOn(window, "removeEventListener");

    const { container, unmount } = render(<EventListIsland {...sampleProps} />);

    const cover = container.querySelector<HTMLElement>("#cover");
    expect(cover?.style.getPropertyValue("--p")).toBe("0.000");
    const listener = addSpy.mock.calls.find(([type]) => type === "scroll")?.[1];
    expect(listener).toBeDefined();
    expect(addSpy).toHaveBeenCalledWith("scroll", listener, { passive: true });

    unmount();

    expect(removeSpy).toHaveBeenCalledWith("scroll", listener);
  });

  it("leaves the cover still when the user prefers reduced motion", () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({ data: [], total: 0, last_page: 0 });
    vi.stubGlobal(
      "matchMedia",
      vi.fn((query: string) => ({ matches: query === "(prefers-reduced-motion: reduce)" })),
    );
    const addSpy = vi.spyOn(window, "addEventListener");

    const { container } = render(<EventListIsland {...sampleProps} />);
    fireEvent.scroll(window);

    const cover = container.querySelector<HTMLElement>("#cover");
    expect(cover?.style.getPropertyValue("--p")).toBe("");
    expect(cover?.style.getPropertyValue("--dim")).toBe("");
    expect(addSpy.mock.calls.some(([type]) => type === "scroll")).toBe(false);
    vi.unstubAllGlobals();
  });

  async function renderEvents(events: EventItem[]) {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: events,
      last_page: 1,
      total: events.length,
    });
    const view = render(<EventListIsland {...sampleProps} />);
    await screen.findAllByText(events[0].title);
    return (id: number) => view.container.querySelector(`[data-event-id="${id}"]`) as HTMLElement;
  }

  it("shows how full an event without online registration is", async () => {
    const offline = { ...sampleEvent, num_online_slots: 0, has_free_online_slots: false };
    const card = await renderEvents([
      { ...offline, id: 1, num_slots: 7, free_slots: 2, occupied_slots: 5 },
      { ...offline, id: 2, num_slots: 2, free_slots: 0, occupied_slots: 3 },
      { ...offline, id: 3, num_slots: 0, free_slots: 0, occupied_slots: 0 },
    ]);

    expect(card(1).querySelector(".event-card-badges")?.textContent).toBe(
      "Pas d'inscription en ligne",
    );
    expect(card(1).querySelector(".event-card-avail-wide")?.textContent).toBe("2 places");
    expect(card(1).querySelector(".event-card-avail-phone")?.textContent).toBe(
      "Pas d'inscription en ligne",
    );
    expect(card(1).querySelector(".event-card-avail--mute")).not.toBeNull();
    expect(card(1).querySelector(".ui-progress--neutral")).not.toBeNull();

    expect(card(2).querySelector(".event-card-avail-wide")?.textContent).toBe("Complet");
    expect(card(2).querySelector(".event-card-slots")?.textContent).toBe("3/2");
    expect(card(2).querySelector<HTMLElement>(".ui-progress__fill")?.style.width).toBe("100%");

    expect(card(3).querySelector(".event-card-footer")?.textContent).toBe(
      "Pas d'inscription en ligne",
    );
    expect(card(3).querySelector(".ui-progress")).toBeNull();
  });
});
