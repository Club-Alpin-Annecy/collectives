import * as eventsApi from "@/api/events";
import EventListIsland, {
  formatEventGroupDate,
  groupEventsByDate,
} from "@/islands/EventList/EventListIsland";
import { registerFrenchLocale } from "@/locale/fr";
import type { EventItem, EventListProps } from "@/types/event";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
    arrowDown: "/static/img/arrow.svg",
    bannerMessage: "<p>Bienvenue sur Collectives</p>",
  },
  initialActivity: null,
};

describe("EventListIsland", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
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
    expect(toggleButton.className).not.toContain("button-primary");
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
    expect(toggleButton.querySelector(".filter-badge")?.textContent).toContain("1");
    expect(screen.getByText("Sorties annulées incluses")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: /Tout effacer/ }));
    expect(screen.queryByText("Sorties annulées incluses")).toBeNull();
    expect(toggleButton.querySelector(".filter-badge")).toBeNull();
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

  it("hides the activity filter hint when an activity is selected", async () => {
    vi.spyOn(eventsApi, "getEvents").mockResolvedValue({
      data: [sampleEvent],
      last_page: 1,
      total: 1,
    });

    render(
      <PrimeReactProvider value={{ locale: "fr" }}>
        <EventListIsland {...sampleProps} />
      </PrimeReactProvider>,
    );

    const activityTrigger = screen.getByRole("button", { name: "Filtrer par activité" });
    const triggerLabel = activityTrigger.querySelector(".activity-filter-trigger-label");
    expect(triggerLabel?.className).toContain("p-placeholder");
    expect(screen.getByText("Toutes activités").className).toContain("p-placeholder");

    fireEvent.click(activityTrigger);

    await waitFor(() => {
      expect(screen.getByLabelText("Alpinisme")).toBeDefined();
      expect(screen.queryByText("Rien de coché : toutes les sorties sont affichées.")).toBeNull();
      expect(screen.queryByText("Effacer")).toBeNull();
    });

    const alpinismeCheckbox = screen.getByLabelText("Alpinisme");
    fireEvent.click(alpinismeCheckbox);

    await waitFor(() => {
      expect(screen.getByText("Effacer")).toBeDefined();
      expect(triggerLabel?.className).not.toContain("p-placeholder");
    });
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
      expect(datepicker?.classList.contains("collectives-list-datepicker")).toBe(true);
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
});
