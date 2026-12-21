import { buildGoogleCalendarUrl, buildIcsContent } from "@/islands/EventPage/AddToCalendarMenu";
import EventPageIsland from "@/islands/EventPage/EventPageIsland";
import type { EventPagePaymentChoiceForm, EventPageProps } from "@/types/eventPage";
import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const baseIcons = {
  back: "/static/img/icon/ionicon/ios-arrow-back.svg",
  calendar: "/static/img/icon/ionicon/md-calendar.svg",
  time: "/static/img/icon/ionicon/md-time.svg",
  document: "/static/img/icon/ionicon/md-document.svg",
  arrowDown: "/static/img/icon/ionicon/ios-arrow-down.svg",
  alert: "/static/img/icon/ionicon/md-alert.svg",
  info: "/static/img/icon/ionicon/md-information-circle-outline.svg",
  check: "/static/img/icon/ionicon/checkmark-outline.svg",
  close: "/static/img/icon/ionicon/md-close-circle-outline.svg",
  ribbon: "/static/img/icon/ionicon/md-ribbon.svg",
  card: "/static/img/icon/ionicon/card-outline.svg",
  refresh: "/static/img/icon/ionicon/refresh.svg",
  exit: "/static/img/icon/ionicon/md-exit.svg",
};

function makeProps(overrides: Partial<EventPageProps> = {}): EventPageProps {
  return {
    id: 1,
    title: "Via ferrata de Passy",
    descriptionRaw: "Belle sortie",
    renderedDescription: "<p>Belle sortie</p>",
    photoUrl: null,
    backUrl: "/collectives/",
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
    activityNames: ["Alpinisme"],
    tags: [{ src: "/static/caf/icon/tag_decouverte.svg", title: "Découverte" }],
    numSlots: 9,
    numOnlineSlots: 9,
    numWaitingList: 4,
    takenSlots: 2,
    pendingCount: 1,
    onlineFreeSlots: 7,
    freeSlots: 7,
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

afterEach(() => {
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

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("opens the participants modal showing abbreviated names for non-editors", () => {
    render(<EventPageIsland {...makeProps()} />);
    fireEvent.click(screen.getByRole("button", { name: "Voir tout" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("Julie M")).toBeInTheDocument();
    expect(screen.getByText("Simon R")).toBeInTheDocument();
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
    expect(
      screen.getByText("Paiement en attente", { selector: ".collective-badge" }),
    ).toBeInTheDocument();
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
    const { container, rerender } = render(
      <EventPageIsland {...makeProps({ photoUrl: "/static/img/cover.jpg" })} />,
    );
    // No photo overlay badge in Option B, single combined line under title
    expect(container.querySelector(".collective-time-badge")).not.toBeInTheDocument();
    const meta = container.querySelector(".collective-meta-line");
    expect(meta).toBeInTheDocument();
    expect(meta?.textContent).toContain("Samedi 26 décembre 2026");
    expect(meta?.textContent).toContain("8h – 17h");
    expect(meta?.querySelectorAll("svg").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("Découverte")).toHaveClass("collective-badge--tag");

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
    vi.useFakeTimers();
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
    vi.useFakeTimers();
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
