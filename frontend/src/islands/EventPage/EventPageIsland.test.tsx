import { buildGoogleCalendarUrl, buildIcsContent } from "@/islands/EventPage/AddToCalendarMenu";
import EventPageIsland from "@/islands/EventPage/EventPageIsland";
import type { EventPagePaymentChoiceForm, EventPageProps } from "@/types/eventPage";
import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const baseIcons = {
  back: "/static/img/icon/ionicon/ios-arrow-back.svg",
  time: "/static/img/icon/ionicon/md-time.svg",
  document: "/static/img/icon/ionicon/md-document.svg",
  arrowDown: "/static/img/icon/ionicon/ios-arrow-down.svg",
  alert: "/static/img/icon/ionicon/md-alert.svg",
  info: "/static/img/icon/ionicon/md-information-circle-outline.svg",
  ribbon: "/static/img/icon/ionicon/md-ribbon.svg",
  card: "/static/img/icon/ionicon/card-outline.svg",
  refresh: "/static/img/icon/ionicon/refresh.svg",
  exit: "/static/img/icon/ionicon/md-exit.svg",
};

const COLEADER = {
  id: 4,
  name: "Camille Roux",
  role: "Co-encadrant(e) en formation",
  avatarUrl: "/static/img/default/users/avatar-04.png",
  profileUrl: null,
};

function makeProps(overrides: Partial<EventPageProps> = {}): EventPageProps {
  return {
    id: 1,
    title: "Via ferrata de Passy",
    descriptionRaw: "Belle sortie",
    renderedDescription: "<p>Belle sortie</p>",
    photoUrl: null,
    photoPhoneUrl: null,
    photoWideUrl: null,
    photoWidth: null,
    photoHeight: null,
    backUrl: "/collectives/",
    loginUrl: "/auth/login",
    startIsoDate: "2026-12-26",
    endIsoDate: "2026-12-26",
    startTimeStr: "08:00",
    endTimeStr: "17:00",
    dateRangeLabel: "Samedi 26 décembre 2026 | 8h-17h",
    startDateLabel: "samedi 26 décembre 2026",
    durationLabel: "1 journée",
    visibilityBadge: null,
    statusBadge: null,
    eventTypeIcon: { src: "/static/caf/icon/collective.svg", title: "Collective" },
    eventTypeName: "Collective",
    activityIcons: [{ src: "/static/caf/icon/alpinisme.svg", title: "Alpinisme" }],
    tags: [{ src: "/static/caf/icon/tag_decouverte.svg", title: "Découverte" }],
    numSlots: 9,
    numWaitingList: 4,
    takenSlots: 2,
    pendingCount: 1,
    onlineFreeSlots: 7,
    emptySlotsToShow: 6,
    hasFreeSlots: true,
    hasFreeOnlineSlots: true,
    hasFreeWaitingSlots: true,
    showWaitingBlock: false,
    registrationOpenRangeLabel: "du 1 déc. au 24 déc.",
    registrationOpenDateShort: "mar. 1 déc.",
    registrationCloseDateShort: "jeu. 24 déc.",
    registrationCloseDateTimeLabel: "jeudi 24 décembre 2026 à 18h",
    minPriceLabel: "à partir de 15,00 €",
    requiresPayment: true,
    leaders: [
      {
        id: 1,
        name: "Aurélie Petit",
        role: "Responsable",
        avatarUrl: "/static/img/default/users/avatar-01.png",
        profileUrl: "/profile/leader/1",
      },
    ],
    coleaders: [],
    participants: [
      {
        id: 2,
        name: "Julie M",
        role: "Participant",
        avatarUrl: "/static/img/default/users/avatar-02.png",
        profileUrl: null,
      },
      {
        id: 3,
        name: "Simon R",
        role: "Participant",
        avatarUrl: "/static/img/default/users/avatar-03.png",
        profileUrl: null,
      },
    ],
    waitingParticipants: [],
    prices: [
      {
        itemTitle: "Sortie",
        priceTitle: "Adhérent",
        amountFormatted: "25,00 €",
        meta: [],
        userGroupTextHtml: null,
      },
    ],
    files: [],
    userAnswers: [],
    retexHtml: null,
    cardState: "open",
    csrfToken: "csrf-test-token",
    selfRegisterUrl: "/collectives/1/self_register",
    paymentChoicesUrl: "/api/event/1/payment-choices/",
    selfUnregisterUrl: "/collectives/1/self_unregister",
    forceSyncUrl: "/profile/force_sync",
    paymentsTermsUrl: "/static/cgv.pdf",
    guideTermsUrl: "/static/guide.pdf",
    guideTermsTitle: "Guide des collectives",
    canUnregister: false,
    isLateUnregister: false,
    enableSanctions: true,
    needsLicenseRenewal: false,
    suspensionEndDateLabel: null,
    badPhoneMessages: [],
    conditions: {
      licenseTypes: null,
      hasValidLicense: true,
      userGroupTextHtml: null,
      inUserGroup: true,
    },
    upcomingPriceChoices: [],
    countdownSeconds: null,
    cardStateAtOpening: null,
    paymentChoiceForm: null,
    pendingPayments: [],
    icons: baseIcons,
    ...overrides,
  };
}

const PAYMENT_FORM: EventPagePaymentChoiceForm = {
  actionUrl: "/collectives/1/self_register",
  isLeader: false,
  isFinalizing: false,
  label: "Tarif",
  options: [
    {
      id: "item_price-0",
      name: "item_price",
      value: "10",
      label: "Adhérent 25 €",
      checked: true,
    },
    {
      id: "item_price-1",
      name: "item_price",
      value: "11",
      label: "Jeune 15 €",
      checked: false,
    },
  ],
  acceptTermsName: "accept_payment_terms",
  acceptTermsHidden: false,
  acceptTermsChecked: false,
  acceptGuideName: "accept_guide",
  acceptGuideChecked: false,
  submitName: "submit",
  submitLabel: "S'inscrire et payer",
  paymentsTermsUrl: "/static/cgv.pdf",
  guideTermsUrl: "/static/guide.pdf",
  guideTermsTitle: "Guide des collectives",
};

function mockPaymentChoices(form: EventPagePaymentChoiceForm | null = PAYMENT_FORM) {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ form }) });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

// The fixture events are in December 2026: without a fixed date they become past events.
const NOW = new Date("2026-12-01T12:00:00");

// Only Date is faked, so that user events and timers still work.
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
});

/** Fakes the timers too, for the countdowns. */
function fakeAllTimers() {
  vi.useRealTimers();
  vi.useFakeTimers({ now: NOW });
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("EventPageIsland", () => {
  it("renders title, description, prices, and open registration card", () => {
    render(<EventPageIsland {...makeProps()} />);
    expect(screen.getByRole("heading", { name: "Via ferrata de Passy" })).toBeInTheDocument();
    expect(screen.getByText("Belle sortie")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Lire la suite/i })).not.toBeInTheDocument();
    expect(screen.getByText("Sortie — Adhérent")).toBeInTheDocument();
    expect(screen.getByText("Ouvertes")).toBeInTheDocument();
    expect(screen.getByText("dont 1 en attente de paiement")).toBeInTheDocument();
    expect(screen.getByText("7 places disponibles en ligne")).toBeInTheDocument();
  });

  it("opens the paid registration modal, fetches the prices and closes on Escape", async () => {
    const fetchMock = mockPaymentChoices();
    render(<EventPageIsland {...makeProps()} />);
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getAllByRole("button", { name: "S'inscrire" })[0]);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Chargement des tarifs…")).toBeInTheDocument();
    expect(await screen.findByLabelText("Adhérent 25 €")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/event/1/payment-choices/");
    expect(screen.getByText(/conditions générales de vente/i)).toBeInTheDocument();
    expect(screen.getByText(/Guide des collectives/i)).toBeInTheDocument();
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);

    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("opens the participants modal showing abbreviated names for non-editors", () => {
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Voir tout" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Julie M")).toBeInTheDocument();
    expect(screen.getByText("Simon R")).toBeInTheDocument();
  });

  it.each([
    ["with a leader", {}],
    ["without a leader", { leaders: [] }],
  ])("lists the co-leaders in the participants modal, %s", (_, overrides) => {
    render(<EventPageIsland {...makeProps({ coleaders: [COLEADER], ...overrides })} />);
    fireEvent.click(screen.getByRole("button", { name: "Voir tout" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByText("Encadrement")).toBeInTheDocument();
    expect(dialog.getByText(COLEADER.name)).toBeInTheDocument();
    expect(dialog.getByText(COLEADER.role)).toBeInTheDocument();
  });

  it("renders waiting list modal rules when full with waiting list open", () => {
    render(
      <EventPageIsland
        {...makeProps({
          cardState: "full_waiting_list_open",
          hasFreeOnlineSlots: false,
          hasFreeSlots: false,
          showWaitingBlock: true,
        })}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "S'inscrire à la liste d'attente" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/plusieurs listes d'attente simultanées/i)).toBeInTheDocument();
  });

  it("shows late unregistration suspension sentence only when ENABLE_SANCTIONS is true", () => {
    const { rerender } = render(
      <EventPageIsland
        {...makeProps({
          cardState: "registered",
          canUnregister: true,
          isLateUnregister: true,
          enableSanctions: false,
        })}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Se désinscrire/i }));
    expect(screen.getByText(/Votre désinscription est tardive/i)).toBeInTheDocument();
    expect(screen.queryByText(/suspension temporaire/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Annuler" }));
    rerender(
      <EventPageIsland
        {...makeProps({
          cardState: "registered",
          canUnregister: true,
          isLateUnregister: true,
          enableSanctions: true,
        })}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Se désinscrire/i }));
    expect(screen.getByText(/suspension temporaire/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Message pour l'encadrant/)).toBeInTheDocument();
  });

  it("disables registration when phone is missing or conditions are not met", () => {
    const { rerender } = render(
      <EventPageIsland
        {...makeProps({
          cardState: "missing_phone",
          badPhoneMessages: [
            'Veuillez mettre à jour <a href="https://extranet-clubalpin.com">FFCAM</a>',
          ],
        })}
      />,
    );
    expect(screen.getByRole("button", { name: "S'inscrire" })).toBeDisabled();
    expect(screen.getByRole("link", { name: "FFCAM" })).toBeInTheDocument();

    rerender(<EventPageIsland {...makeProps({ cardState: "conditions_not_met" })} />);
    expect(screen.getByRole("button", { name: "Inscription impossible" })).toBeDisabled();
  });

  it("renders pending payment, rejected, unregistered, full, and closed states", () => {
    const { rerender } = render(
      <EventPageIsland
        {...makeProps({
          cardState: "payment_pending",
          pendingPayments: [
            {
              id: 7,
              amountFormatted: "25,00 €",
              itemTitle: "Sortie",
              priceTitle: "Adhérent",
              payUrl: "/payment/request/7",
              isSubmittedToProcessor: true,
            },
          ],
        })}
      />,
    );
    expect(screen.getByText("Paiement en attente", { selector: ".ui-badge" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Procéder au paiement/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Vérifier mon paiement/i })).toBeInTheDocument();

    rerender(<EventPageIsland {...makeProps({ cardState: "rejected" })} />);
    expect(screen.getByText("Refusée")).toBeInTheDocument();

    rerender(<EventPageIsland {...makeProps({ cardState: "unregistered" })} />);
    expect(screen.getByText("Désinscrit")).toBeInTheDocument();

    rerender(<EventPageIsland {...makeProps({ cardState: "full" })} />);
    expect(screen.getAllByRole("button", { name: "Complet" })[0]).toBeDisabled();

    rerender(<EventPageIsland {...makeProps({ cardState: "closed" })} />);
    expect(screen.getByRole("button", { name: "Inscriptions closes" })).toBeDisabled();
  });

  it("renders Option B single date+time line without duplication, multi-day range, and blue tags", () => {
    const { container, rerender } = render(<EventPageIsland {...makeProps()} />);
    // No time badge in Option B, single combined line under title
    expect(container.querySelector(".collective-time-badge")).not.toBeInTheDocument();
    const meta = container.querySelector(".collective-meta-line");
    expect(meta).toBeInTheDocument();
    expect(meta?.textContent).toContain("Samedi 26 décembre 2026");
    expect(meta?.textContent).toContain("8h – 17h");
    expect(meta?.querySelectorAll("svg").length).toBeGreaterThanOrEqual(2);
    expect(container.querySelector(".collective-card .ui-badge")).toHaveClass("ui-badge--info");

    // Multi-day event with times
    rerender(
      <EventPageIsland
        {...makeProps({
          startIsoDate: "2026-12-26",
          endIsoDate: "2026-12-27",
          startTimeStr: "08:00",
          endTimeStr: "17:00",
        })}
      />,
    );
    expect(container.querySelector(".collective-meta-line")?.textContent).toMatch(
      /Du sam\. 26 déc\. \(8h\) au dim\. 27 déc\. 2026 \(17h\)/i,
    );

    // Multi-day all-day event (no times)
    rerender(
      <EventPageIsland
        {...makeProps({
          startIsoDate: "2027-01-12",
          endIsoDate: "2027-01-16",
          startTimeStr: "00:00",
          endTimeStr: "00:00",
        })}
      />,
    );
    expect(container.querySelector(".collective-meta-line")?.textContent).toMatch(
      /Du mar\. 12 janv\. au sam\. 16 janv\. 2027/i,
    );
  });

  it("opens the in-house add-to-calendar dropdown with Google link and ICS generator", () => {
    const props = makeProps();
    render(<EventPageIsland {...props} />);
    fireEvent.click(screen.getByRole("button", { name: /Ajouter à mon agenda/i }));
    const googleLink = screen.getByRole("menuitem", { name: /Google Agenda/i });
    expect(googleLink).toHaveAttribute("href", buildGoogleCalendarUrl(props));
    expect(screen.getByRole("menuitem", { name: /\.ics/i })).toBeInTheDocument();

    const ics = buildIcsContent(props);
    expect(ics).toContain("BEGIN:VEVENT");
    expect(ics).toContain("DTSTART;TZID=Europe/Paris:20261226T080000");
    expect(ics).toContain("SUMMARY:Via ferrata de Passy");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("renders payment option price schedule as a smaller subtitle", async () => {
    mockPaymentChoices({
      ...PAYMENT_FORM,
      options: [
        {
          id: "item_price-0",
          name: "item_price",
          value: "7",
          label:
            "Pass séjour — Early bird : 220,00 € (jusqu'au jeudi 31 décembre 2026: 220,00 €;  à partir du vendredi 1 janvier 2027: 250,00 €)",
          checked: true,
        },
      ],
    });
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(screen.getAllByRole("button", { name: "S'inscrire" })[0]);
    expect(await screen.findByText("Pass séjour — Early bird : 220,00 €")).toBeInTheDocument();
    const meta = document.querySelector(".collective-choice-form--meta");
    expect(meta).toBeInTheDocument();
    expect(meta?.textContent).toBe(
      "jusqu'au jeudi 31 décembre 2026: 220,00 € · à partir du vendredi 1 janvier 2027: 250,00 €",
    );
  });

  it("shows a notice when no price applies to the member", async () => {
    mockPaymentChoices(null);
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(screen.getAllByRole("button", { name: "S'inscrire" })[0]);
    expect(await screen.findByText(/ne s'appliquent pas à votre profil/)).toBeInTheDocument();
  });

  it("lets the member retry when the prices cannot be loaded", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 500, json: async () => ({}) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ form: PAYMENT_FORM }) });
    vi.stubGlobal("fetch", fetchMock);
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(screen.getAllByRole("button", { name: "S'inscrire" })[0]);

    expect(await screen.findByText(/Impossible de charger les tarifs/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(await screen.findByLabelText("Adhérent 25 €")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("does not fetch prices for the waiting list nor for a free event", async () => {
    const fetchMock = mockPaymentChoices();
    const { unmount } = render(
      <EventPageIsland {...makeProps({ cardState: "waiting_list_only", requiresPayment: true })} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "S'inscrire à la liste d'attente" }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    unmount();

    render(<EventPageIsland {...makeProps({ requiresPayment: false })} />);
    fireEvent.click(screen.getAllByRole("button", { name: "S'inscrire" })[0]);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).not.toHaveBeenCalled());
  });

  it("shows the countdown in the disabled button, then enables registration without reload", async () => {
    mockPaymentChoices();
    fakeAllTimers();
    try {
      render(
        <EventPageIsland
          {...makeProps({
            cardState: "not_yet_open",
            countdownSeconds: 2,
            cardStateAtOpening: "open",
          })}
        />,
      );
      const button = screen.getByRole("button", { name: "Ouverture dans 2 s" });
      expect(button).toBeDisabled();
      expect(screen.getByText(/À l'ouverture/)).toBeInTheDocument();

      act(() => {
        vi.advanceTimersByTime(1000);
      });
      expect(screen.getByRole("button", { name: "Ouverture dans 1 s" })).toBeDisabled();

      act(() => {
        vi.advanceTimersByTime(1000);
      });
      // Card and mobile sticky bar both offer the button
      const registerButtons = screen.getAllByRole("button", { name: "S'inscrire" });
      expect(registerButtons.length).toBeGreaterThan(0);
      for (const button of registerButtons) {
        expect(button).toBeEnabled();
      }

      // The modal has the price form that the server computed for the opening
      fireEvent.click(registerButtons[0]);
      vi.useRealTimers();
      expect(await screen.findByText("Adhérent 25 €")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("offers the waiting list when the event is full at opening", () => {
    fakeAllTimers();
    try {
      render(
        <EventPageIsland
          {...makeProps({
            cardState: "not_yet_open",
            countdownSeconds: 1,
            cardStateAtOpening: "full_waiting_list_open",
          })}
        />,
      );
      expect(
        screen.getByText(/vous pourrez vous inscrire à la liste d'attente/),
      ).toBeInTheDocument();
      act(() => {
        vi.advanceTimersByTime(1000);
      });
      expect(screen.getByRole("button", { name: "S'inscrire à la liste d'attente" })).toBeEnabled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows no countdown without countdownSeconds", () => {
    render(<EventPageIsland {...makeProps({ cardState: "not_yet_open" })} />);
    expect(screen.getByRole("button", { name: /^Ouverture le/ })).toBeDisabled();
    expect(screen.queryByText(/Ouverture dans/)).not.toBeInTheDocument();
  });
});

describe("registration drawer (phones)", () => {
  const stickyBar = () => within(document.querySelector(".collective-sticky-bar") as HTMLElement);

  it("opens on the registration step from the sticky bar, and goes back to the summary", async () => {
    mockPaymentChoices();
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(stickyBar().getByRole("button", { name: "S'inscrire" }));

    // one sheet only: the step is in the drawer, not in a second dialog
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("dialog", { name: "S'inscrire" })).toBeInTheDocument();
    expect(await screen.findByLabelText("Adhérent 25 €")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Retour" }));
    const drawer = within(screen.getByRole("dialog", { name: "Inscription" }));
    expect(drawer.getByText("7 places disponibles en ligne")).toBeInTheDocument();

    // from the summary, the same step opens inside the same drawer
    fireEvent.click(drawer.getByRole("button", { name: "S'inscrire" }));
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("dialog", { name: "S'inscrire" })).toBeInTheDocument();

    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("lists the participants from the sticky bar, with the action at the bottom", () => {
    const props = makeProps();
    render(<EventPageIsland {...props} />);
    fireEvent.click(stickyBar().getByRole("button", { name: /7 places 2 inscrits/ }));
    const drawer = screen.getByRole("dialog", { name: "Inscription" });
    for (const person of props.participants) {
      expect(within(drawer).getByText(person.name)).toBeInTheDocument();
    }
    const foot = drawer.querySelector(".collective-reg--foot") as HTMLElement;
    expect(within(foot).getByRole("button", { name: "S'inscrire" })).toBeInTheDocument();
  });

  it("leaves the co-leaders out of the drawer's participant list", () => {
    render(<EventPageIsland {...makeProps({ coleaders: [COLEADER] })} />);
    fireEvent.click(stickyBar().getByRole("button", { name: /inscrits/ }));
    const drawer = within(screen.getByRole("dialog", { name: "Inscription" }));
    expect(drawer.getByText("Julie M")).toBeInTheDocument();
    expect(drawer.queryByText(COLEADER.name)).not.toBeInTheDocument();
  });

  it("links to the login page for an anonymous visitor", () => {
    render(<EventPageIsland {...makeProps({ cardState: "not_authenticated" })} />);
    expect(stickyBar().getByRole("link", { name: "Se connecter" })).toHaveAttribute(
      "href",
      "/auth/login",
    );
  });

  it("says why the registration is blocked, without a button", () => {
    render(
      <EventPageIsland
        {...makeProps({ cardState: "suspended", takenSlots: 0, participants: [] })}
      />,
    );
    expect(stickyBar().getByRole("button")).toHaveAccessibleName(/Compte suspendu Aucun inscrit/);
  });

  it("does not duplicate the id of the registration card", () => {
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(stickyBar().getByRole("button", { name: "S'inscrire" }));
    expect(document.querySelectorAll("#registration-card")).toHaveLength(1);
  });

  it("opens the waiting list step when the event is full", () => {
    render(<EventPageIsland {...makeProps({ cardState: "full_waiting_list_open" })} />);
    fireEvent.click(stickyBar().getByRole("button", { name: "Liste d'attente" }));
    expect(screen.getByRole("dialog", { name: "Liste d'attente" })).toBeInTheDocument();
  });

  it("shows the whole state in the drawer when there is nothing to do yet", () => {
    render(<EventPageIsland {...makeProps({ cardState: "closed" })} />);
    expect(stickyBar().getAllByRole("button")).toHaveLength(1);
    fireEvent.click(stickyBar().getByRole("button", { name: /Inscriptions closes/ }));
    const drawer = screen.getByRole("dialog", { name: "Inscription" });
    expect(within(drawer).getByText("Inscriptions closes")).toBeInTheDocument();
  });

  it("opens the summary from the countdown button, which enables registration at zero", () => {
    fakeAllTimers();
    try {
      render(
        <EventPageIsland
          {...makeProps({
            cardState: "not_yet_open",
            countdownSeconds: 2,
            cardStateAtOpening: "open",
          })}
        />,
      );
      expect(stickyBar().getByRole("button", { name: "Dans 2 s" })).toBeEnabled();
      fireEvent.click(stickyBar().getByRole("button", { name: "Dans 2 s" }));
      expect(screen.getByRole("dialog", { name: "Inscription" })).toBeInTheDocument();
      act(() => {
        vi.advanceTimersByTime(2000);
      });
      const drawer = within(screen.getByRole("dialog", { name: "Inscription" }));
      expect(drawer.getByRole("button", { name: "S'inscrire" })).toBeEnabled();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("event cover", () => {
  const cover = () => document.querySelector(".collective-cover") as HTMLElement;
  const card = () => within(document.querySelector(".collective-card") as HTMLElement);
  const stubReducedMotion = (matches: boolean) =>
    vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({ matches }));
  /** Returns a function calling every observer, as a resize would. */
  const stubResizeObserver = () => {
    const callbacks: (() => void)[] = [];
    vi.stubGlobal(
      "ResizeObserver",
      class {
        constructor(callback: () => void) {
          callbacks.push(callback);
        }
        observe() {}
        disconnect() {}
      },
    );
    return () => {
      for (const callback of callbacks) {
        callback();
      }
    };
  };
  const scrollTo = (scrollY: number) => {
    let frame = () => {};
    vi.stubGlobal("scrollY", scrollY);
    vi.stubGlobal("requestAnimationFrame", (callback: () => void) => {
      frame = callback;
      return 1;
    });
    fireEvent.scroll(window);
    frame();
  };

  /** A photo small enough in height to carry the title on a 1280px cover. */
  const wideShot = { photoUrl: "/static/img/cover.jpg", photoWidth: 1920, photoHeight: 640 };
  /** jsdom does no layout: every element gets the width, and the height of the heading. */
  const stubLayout = (width: number, headingHeight = 200) => {
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(width);
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(headingHeight);
  };
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("carries the single title on the photo, and the card does not repeat it", () => {
    stubLayout(1280);
    render(<EventPageIsland {...makeProps(wideShot)} />);
    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(cover()).toContainElement(headings[0]);
    expect(cover().querySelector(".collective-cover-img")).toHaveAttribute("alt", "");
    expect(card().queryByText("Via ferrata de Passy")).not.toBeInTheDocument();
    expect(within(cover()).getByAltText("Alpinisme")).toBeInTheDocument();
    expect(card().queryByAltText("Alpinisme")).not.toBeInTheDocument();
  });

  it("renders a band with the activity icons when there is no photo", () => {
    render(<EventPageIsland {...makeProps()} />);
    expect(cover()).toHaveClass("collective-cover--plain");
    expect(within(cover()).getByRole("heading", { level: 1 })).toBeInTheDocument();
    expect(within(cover()).getByAltText("Collective")).toBeInTheDocument();
    expect(within(cover()).getByAltText("Alpinisme")).toBeInTheDocument();
    expect(card().queryByAltText("Alpinisme")).not.toBeInTheDocument();
  });

  it("shows the logos above the title and the tags under it, on the photo", () => {
    stubLayout(1280);
    render(<EventPageIsland {...makeProps(wideShot)} />);
    const title = screen.getByRole("heading", { level: 1 });
    expect(within(title.previousElementSibling as HTMLElement).getByAltText("Alpinisme")).not.toBe(
      null,
    );
    expect(within(title.nextElementSibling as HTMLElement).getByText("Découverte")).toHaveClass(
      "ui-badge--overlay",
    );
    expect(card().queryByText("Découverte")).not.toBeInTheDocument();
  });

  it("names a logo in a tooltip, without the native one", async () => {
    render(<EventPageIsland {...makeProps()} />);
    const logo = within(cover()).getByAltText("Alpinisme");
    expect(logo).not.toHaveAttribute("title");
    expect(logo).toHaveAttribute("tabindex", "0");
    fireEvent.focus(logo);
    // jsdom does no layout: the tooltip stays unplaced, so hidden
    expect(await screen.findByRole("tooltip", { hidden: true })).toHaveTextContent("Alpinisme");
  });

  it("has the tags in the band and in the card without a photo, one per screen size", () => {
    render(<EventPageIsland {...makeProps()} />);
    expect(within(cover()).getByText("Découverte")).toBeInTheDocument();
    expect(card().getByText("Découverte")).toBeInTheDocument();
  });

  it.each([null, "/static/img/cover.jpg"])(
    "marks the logos past the third one, for the phone band (photo: %s)",
    (photoUrl) => {
      const activityIcons = ["Alpinisme", "Escalade", "Ski", "Raquette"].map((title) => ({
        src: `/static/caf/icon/${title}.svg`,
        title,
      }));
      render(<EventPageIsland {...makeProps({ photoUrl, activityIcons })} />);
      const extras = [...document.querySelectorAll(".collective-logo--extra")];
      expect(extras.map((img) => img.getAttribute("alt"))).toEqual(["Ski", "Raquette"]);
    },
  );

  it("keeps the logos that are not shown out of the keyboard's way", () => {
    const resize = stubResizeObserver();
    const activityIcons = ["Alpinisme", "Escalade"].map((title) => ({
      src: `/static/caf/icon/${title}.svg`,
      title,
    }));
    render(<EventPageIsland {...makeProps({ activityIcons })} />);
    const logos = [...cover().querySelectorAll<HTMLImageElement>(".collective-logo")];
    // The second is shrunk for screen readers, the third wrapped out of the line
    [
      [0, 28],
      [0, 1],
      [44, 28],
    ].forEach(([offsetTop, offsetWidth], index) => {
      Object.defineProperties(logos[index], {
        offsetTop: { value: offsetTop },
        offsetWidth: { value: offsetWidth },
      });
    });
    resize();
    expect(logos.map((logo) => logo.tabIndex)).toEqual([0, -1, -1]);
  });

  const photo = () => cover().querySelector(".collective-cover-img") as HTMLImageElement;
  const renderPhoto = (photoWidth: number | null, photoHeight: number | null) =>
    render(<EventPageIsland {...makeProps({ ...wideShot, photoWidth, photoHeight })} />);
  /** The single title of the page, which is either on the cover or in the card. */
  const expectTitleIn = (place: "cover" | "card") => {
    const headings = screen.getAllByRole("heading", { level: 1 });
    expect(headings).toHaveLength(1);
    expect(cover().contains(headings[0] ?? null)).toBe(place === "cover");
  };
  const coverStyle = (property: string) =>
    Number.parseFloat(cover().style.getPropertyValue(property));

  // A 1280px cover is at most 512px high; a phone one as high as it is wide
  it.each([
    ["covers the width", 1280, [1920, 640], "cover", 427, 0],
    ["is within 2% of the maximum height", 1280, [1920, 780], "cover", 520, 0],
    ["is too high to cover the width", 1280, [1920, 790], "card", 512, 24],
    ["would be enlarged more than 15%", 1280, [1000, 300], "card", 393, 24],
    ["is too high on a phone", 390, [2000, 3000], "card", 390, 16],
    ["is lower than the heading", 390, [1920, 530], "card", 108, 0],
  ] as const)("sizes a photo which %s", (_case, width, size, place, height, margin) => {
    stubLayout(width);
    renderPhoto(size[0], size[1]);
    expectTitleIn(place);
    expect(coverStyle("--cover-height")).toBeCloseTo(height, 0);
    expect(coverStyle("--photo-margin")).toBe(margin);
    expect(cover().classList.contains("collective-cover--titled")).toBe(place === "cover");
  });

  it("shows logos, title, tags then date in the card", () => {
    stubLayout(1280);
    renderPhoto(500, 400);
    const title = screen.getByRole("heading", { level: 1 });
    expect(
      within(title.previousElementSibling as HTMLElement).getByAltText("Alpinisme"),
    ).toBeInTheDocument();
    expect(within(title.nextElementSibling as HTMLElement).getByText("Découverte")).toHaveClass(
      "ui-badge--info",
    );
    expect(title.parentElement?.nextElementSibling).toHaveClass("collective-meta-line");
    expect(screen.getAllByText("Découverte")).toHaveLength(1);
  });

  it("keeps the title on the band without a photo", () => {
    stubLayout(1280);
    render(<EventPageIsland {...makeProps()} />);
    expectTitleIn("cover");
  });

  it("leaves a photo of unknown size at its own size, with the title in the card", () => {
    stubLayout(1280);
    renderPhoto(null, null);
    expectTitleIn("card");
    expect(cover()).toHaveClass("collective-cover--unsized");
    expect(cover().style.getPropertyValue("--cover-height")).toBe("");
  });

  it("moves the title both ways when the cover is resized, keeping its tooltips", async () => {
    const resize = stubResizeObserver();
    stubLayout(1280);
    renderPhoto(1920, 640);
    expectTitleIn("cover");
    stubLayout(2400);
    act(resize);
    expectTitleIn("card");
    fireEvent.focus(screen.getByAltText("Alpinisme"));
    expect(await screen.findByRole("tooltip", { hidden: true })).toHaveTextContent("Alpinisme");
    stubLayout(1280);
    act(resize);
    expectTitleIn("cover");
    expect(photo()).toBeInTheDocument();
  });

  it("offers each screen its own file", () => {
    render(
      <EventPageIsland
        {...makeProps({
          photoUrl: "/photo-1920.jpg",
          photoPhoneUrl: "/photo-800.jpg",
          photoWideUrl: "/photo-3840.jpg",
        })}
      />,
    );
    const sources = [...cover().querySelectorAll("picture source")];
    expect(sources.map((s) => [s.getAttribute("media"), s.getAttribute("srcset")])).toEqual([
      ["(max-width: 700px)", "/photo-800.jpg"],
      ["(min-width: 2209px)", "/photo-3840.jpg"],
    ]);
    expect(photo()).toHaveAttribute("src", "/photo-1920.jpg");
  });

  it("follows the scroll position, and stops listening on unmount", () => {
    stubReducedMotion(false);
    const added = vi.spyOn(window, "addEventListener");
    const removed = vi.spyOn(window, "removeEventListener");
    const { unmount } = render(<EventPageIsland {...makeProps()} />);
    const element = cover();
    Object.defineProperty(element, "offsetHeight", { value: 400 });
    const listener = added.mock.calls.find(([type]) => type === "scroll")?.[1];
    expect(listener).toBeDefined();

    scrollTo(100);
    expect(element.style.getPropertyValue("--p")).toBe("0.250");
    expect(element.style.getPropertyValue("--sy")).toBe("100");
    scrollTo(1000);
    expect(element.style.getPropertyValue("--p")).toBe("1.000");
    expect(element.style.getPropertyValue("--sy")).toBe("600");

    unmount();
    expect(removed).toHaveBeenCalledWith("scroll", listener);
    added.mockRestore();
    removed.mockRestore();
  });

  it("sets nothing when the member prefers reduced motion", () => {
    stubReducedMotion(true);
    render(<EventPageIsland {...makeProps()} />);
    scrollTo(100);
    expect(cover().getAttribute("style")).toBeNull();
  });
});
