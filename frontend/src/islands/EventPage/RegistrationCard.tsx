import { AvatarStack } from "@/components/ui/AvatarStack";
import { Badge } from "@/components/ui/Badge";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { ProgressBar } from "@/components/ui/ProgressBar";
import {
  type ModalView,
  ParticipantsBody,
  PaymentItemChoiceForm,
} from "@/islands/EventPage/EventPageModals";
import type { EventPageProps } from "@/types/eventPage";
import { type ReactNode, createContext, useContext, useEffect, useState } from "react";
import { createPortal } from "react-dom";

export type EventModalType = ModalView | null;

interface RegistrationCardProps {
  props: EventPageProps;
  onOpenModal: (modal: EventModalType) => void;
  /**
   * "card" is the block of the page sidebar; "drawer" is the same content inside the
   * mobile drawer, which already has a title and no card chrome.
   */
  variant?: "card" | "drawer";
}

/** Null in the page sidebar; in the drawer, `foot` is the bottom of the sheet. */
const DrawerContext = createContext<{ foot: HTMLElement | null } | null>(null);

/** Main actions of the card. In the drawer, they stay at the bottom of the sheet. */
function CardActions({ children }: { children: ReactNode }) {
  const foot = useContext(DrawerContext)?.foot;
  return foot ? createPortal(children, foot) : children;
}

function CardHead({
  variant,
  badge,
}: {
  variant: "info" | "success" | "warning" | "danger" | "neutral";
  badge: string;
}) {
  const inDrawer = useContext(DrawerContext);
  return (
    <div className="collective-reg--top">
      {!inDrawer && <h2 className="collective-section-title collective-reg--title">Inscription</h2>}
      {badge && <Badge variant={variant}>{badge}</Badge>}
    </div>
  );
}

function SlotCounter({
  props,
  barVariant,
}: { props: EventPageProps; barVariant?: "warning" | "danger" }) {
  return (
    <div>
      <div className="collective-reg--count">
        <b>
          {props.takenSlots} / {props.numSlots}
        </b>
        <span>inscrits</span>
      </div>
      <ProgressBar value={props.takenSlots} max={props.numSlots} tone={barVariant} />
      {props.pendingCount > 0 && (
        <div className="collective-reg--sub">dont {props.pendingCount} en attente de paiement</div>
      )}
    </div>
  );
}

function WaitingCounter({ props }: { props: EventPageProps }) {
  // The drawer lists the waiting people, under its own count
  const inDrawer = useContext(DrawerContext);
  if (inDrawer) {
    return null;
  }
  const count = props.waitingParticipants.length;
  const max = props.numWaitingList;
  const barVariant = props.hasFreeWaitingSlots ? "warning" : "danger";
  return (
    <div>
      <div className="collective-reg--wait">
        <span>Liste d'attente</span>
        <span className="collective-muted">
          {count} / {max} places
        </span>
      </div>
      <ProgressBar value={count} max={max} tone={barVariant} />
    </div>
  );
}

function ParticipantsSummary({
  props,
  onOpenParticipants,
}: {
  props: EventPageProps;
  onOpenParticipants: () => void;
}) {
  const inDrawer = useContext(DrawerContext);
  // The drawer lists everyone, whatever the state of the registration
  if (inDrawer) {
    return null;
  }
  const hasPeople = props.participants.length > 0 || props.waitingParticipants.length > 0;
  return (
    <div className="collective-reg--participants">
      <AvatarStack people={props.participants} emptySlots={props.emptySlotsToShow} />
      {hasPeople && (
        <Button variant="text" compact onClick={onOpenParticipants}>
          Voir tout
        </Button>
      )}
    </div>
  );
}

function ConditionDotIcon({ ok }: { ok: boolean }) {
  return (
    <span className={`collective-cond--dot ${ok ? "is-ok" : "is-ko"}`} aria-hidden="true">
      {ok ? (
        <svg
          width="12"
          height="12"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="3.2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <polyline points="20 6 9 17 4 12" />
        </svg>
      ) : (
        <svg
          width="11"
          height="11"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="3.2"
          strokeLinecap="round"
          aria-hidden="true"
        >
          <line x1="6" y1="6" x2="18" y2="18" />
          <line x1="18" y1="6" x2="6" y2="18" />
        </svg>
      )}
    </span>
  );
}

function ConditionsBlock({ props }: { props: EventPageProps }) {
  const { licenseTypes, hasValidLicense, userGroupTextHtml, inUserGroup } = props.conditions;
  if (!licenseTypes && !userGroupTextHtml) {
    return null;
  }
  return (
    <>
      <div className="collective-hr" />
      <div className="collective-reg--conditions">
        <div className="collective-eyebrow">Conditions d'inscription</div>
        {licenseTypes && (
          <div className="collective-cond">
            <ConditionDotIcon ok={hasValidLicense} />
            <span>
              Les inscriptions en ligne sont restreintes aux licences de type {licenseTypes},{" "}
              {hasValidLicense ? (
                "ce qui est votre cas."
              ) : (
                <strong>ce qui n'est pas votre cas.</strong>
              )}
            </span>
          </div>
        )}
        {userGroupTextHtml && (
          <div className="collective-cond">
            <ConditionDotIcon ok={inUserGroup} />
            <span>
              Les inscriptions en ligne sont restreintes aux{" "}
              <span
                // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-rendered partials/user-group-text.html
                dangerouslySetInnerHTML={{ __html: userGroupTextHtml }}
              />
              ,{" "}
              {inUserGroup ? (
                "dont vous faites partie."
              ) : (
                <strong>dont vous ne faites pas partie.</strong>
              )}
            </span>
          </div>
        )}
      </div>
    </>
  );
}

export function formatCountdown(remainingSeconds: number): string {
  const safe = Math.max(0, remainingSeconds);
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = safe % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  if (hours > 0) {
    return `${hours} h ${pad(minutes)} min`;
  }
  if (minutes > 0) {
    return `${minutes} min ${pad(seconds)} s`;
  }
  return `${seconds} s`;
}

/**
 * Seconds left before registrations open, or null when there is no countdown.
 *
 * The delay comes from the server clock, not from the visitor's one.
 */
export function useRegistrationCountdown(seconds: number | null): number | null {
  const [remaining, setRemaining] = useState(
    seconds === null ? null : Math.max(0, Math.ceil(seconds)),
  );

  useEffect(() => {
    if (seconds === null) {
      setRemaining(null);
      return;
    }
    const opening = Date.now() + seconds * 1000;
    const update = () => {
      const left = Math.max(0, Math.ceil((opening - Date.now()) / 1000));
      setRemaining(left);
      if (left === 0) {
        window.clearInterval(intervalId);
      }
    };
    const intervalId = window.setInterval(update, 1000);
    update();
    return () => window.clearInterval(intervalId);
  }, [seconds]);

  return remaining;
}

/** What the member will be able to do once registrations open. */
function OpeningPreview({ props }: { props: EventPageProps }) {
  const pluralOnline = props.onlineFreeSlots > 1 ? "s" : "";
  let text: string | null = null;
  switch (props.cardStateAtOpening) {
    case "open":
      text = `${props.onlineFreeSlots} place${pluralOnline} disponible${pluralOnline} en ligne`;
      break;
    case "waiting_list_only":
    case "full_waiting_list_open":
      text = "vous pourrez vous inscrire à la liste d'attente";
      break;
    case "full":
    case "online_quota_reached":
      text = "il n'y aura plus de place en ligne";
      break;
    default:
      return null;
  }
  return <div className="collective-reg--availability">À l'ouverture : {text}</div>;
}

function DeadlineLine({ props }: { props: EventPageProps }) {
  if (!props.registrationCloseDateTimeLabel) {
    return null;
  }
  return (
    <div className="collective-reg--deadline">
      <img src={props.icons.time} alt="" />
      <span>Inscriptions en ligne jusqu'au {props.registrationCloseDateTimeLabel}</span>
    </div>
  );
}

function LicenseRenewalNotice({ props }: { props: EventPageProps }) {
  return (
    <form
      action={props.forceSyncUrl}
      method="post"
      id="refresh_extranet"
      className="collective-reg--form"
    >
      <Notice variant="warning" icon={props.icons.alert}>
        Votre licence va expirer avant la fin de l'événement; votre demande d'inscription a été
        prise en compte, mais ne sera confirmée qu'une fois le renouvellement effectif. Si vous
        venez de renouveler votre licence, merci de resynchroniser vos informations FFCAM via le
        bouton ci-dessous.
      </Notice>
      <Button variant="secondary" type="submit" icon={props.icons.ribbon}>
        Resynchroniser mes informations FFCAM
      </Button>
      <input type="hidden" name="csrf_token" value={props.csrfToken} />
    </form>
  );
}

function RegActions({
  props,
  withPending,
  onOpenUnregister,
}: {
  props: EventPageProps;
  withPending?: boolean;
  onOpenUnregister: () => void;
}) {
  const hasPendingButtons = withPending && props.pendingPayments.length > 0;
  if (!hasPendingButtons && !props.canUnregister) {
    return null;
  }
  return (
    <div className="collective-reg--actions">
      {withPending &&
        props.pendingPayments.map((payment) => (
          <div key={payment.id} className="collective-reg--actions">
            <ButtonLink href={payment.payUrl} icon={props.icons.card}>
              Procéder au paiement
            </ButtonLink>
            {payment.isSubmittedToProcessor && (
              <ButtonLink variant="secondary" href={payment.payUrl} icon={props.icons.refresh}>
                Vérifier mon paiement
              </ButtonLink>
            )}
          </div>
        ))}
      {props.canUnregister && (
        <Button variant="danger" onClick={onOpenUnregister} icon={props.icons.exit}>
          Se désinscrire
        </Button>
      )}
    </div>
  );
}

export function RegistrationCard({ props, onOpenModal, variant = "card" }: RegistrationCardProps) {
  const state = props.cardState;
  const [foot, setFoot] = useState<HTMLDivElement | null>(null);
  const openParticipants = () => onOpenModal("participants");
  const openRegister = () => onOpenModal("register");
  const openWaiting = () => onOpenModal("register_waiting");
  const openUnregister = () => onOpenModal("unregister");

  const waitingAlreadyShown =
    state === "waiting_list_only" ||
    state === "full_waiting_list_open" ||
    state === "full" ||
    state === "waiting";

  const pluralOnline = props.onlineFreeSlots > 1 ? "s" : "";

  return (
    <DrawerContext.Provider value={variant === "drawer" ? { foot } : null}>
      <div
        className={
          variant === "drawer"
            ? "collective-reg collective-reg--drawer"
            : "collective-card collective-reg subscriptions"
        }
        id={variant === "drawer" ? undefined : "registration-card"}
      >
        {state === "no_online_registration" && (
          <>
            <CardHead variant="neutral" badge="Hors ligne" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <Notice icon={props.icons.info}>
              Pas d'inscription en ligne pour cette sortie. Contactez l'encadrant.
            </Notice>
          </>
        )}

        {state === "not_yet_open" && (
          <>
            <CardHead variant="info" badge="Bientôt" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <CardActions>
              <Button className="registration-countdown-button" disabled>
                {props.countdownSeconds === null
                  ? `Ouverture le ${props.registrationOpenDateShort}`
                  : `Ouverture dans ${formatCountdown(props.countdownSeconds)}`}
              </Button>
            </CardActions>
            {props.countdownSeconds !== null && <OpeningPreview props={props} />}
            {props.registrationOpenRangeLabel && (
              <div className="collective-reg--sub">
                Les inscriptions en ligne sont possibles {props.registrationOpenRangeLabel}.
              </div>
            )}
            {props.upcomingPriceChoices.length > 0 && (
              <Notice icon={props.icons.info}>
                Cet événement sera payant ; sous réserve de changement, les tarifs suivants vous
                seront proposés :
                <ul className="collective-reg--price-preview">
                  {props.upcomingPriceChoices.map((choice) => (
                    <li key={choice}>{choice}</li>
                  ))}
                </ul>
              </Notice>
            )}
            <ConditionsBlock props={props} />
          </>
        )}

        {state === "open" && (
          <>
            <CardHead variant="success" badge="Ouvertes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <div className="collective-reg--availability">
              {props.onlineFreeSlots} place{pluralOnline} disponible{pluralOnline} en ligne
            </div>
            <CardActions>
              <Button onClick={openRegister}>S'inscrire</Button>
            </CardActions>
            <DeadlineLine props={props} />
            <ConditionsBlock props={props} />
          </>
        )}

        {state === "online_quota_reached" && (
          <>
            <CardHead variant="warning" badge="Quota en ligne atteint" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <CardActions>
              <Button disabled>S'inscrire</Button>
            </CardActions>
            <div className="collective-reg--sub">
              Le nombre maximum d'inscrits par Internet est atteint. Les places restantes sont
              attribuées par l'encadrant.
            </div>
          </>
        )}

        {state === "waiting_list_only" && (
          <>
            <CardHead variant="info" badge="Liste d'attente" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <WaitingCounter props={props} />
            <CardActions>
              <Button variant="secondary" onClick={openWaiting}>
                S'inscrire à la liste d'attente
              </Button>
            </CardActions>
            <div className="collective-reg--sub">
              Les inscriptions se font par la liste d'attente ; l'encadrant sélectionne les
              participants.
            </div>
            <DeadlineLine props={props} />
            <ConditionsBlock props={props} />
          </>
        )}

        {state === "full_waiting_list_open" && (
          <>
            <CardHead variant="warning" badge="Complet" />
            <SlotCounter props={props} barVariant="danger" />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <WaitingCounter props={props} />
            <CardActions>
              <Button variant="secondary" onClick={openWaiting}>
                S'inscrire à la liste d'attente
              </Button>
            </CardActions>
            <div className="collective-reg--sub">
              Si une place se libère avant la clôture, la première personne de la liste est inscrite
              automatiquement.
            </div>
            <ConditionsBlock props={props} />
          </>
        )}

        {state === "full" && (
          <>
            <CardHead variant="danger" badge="Complet" />
            <SlotCounter props={props} barVariant="danger" />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            {props.showWaitingBlock && <WaitingCounter props={props} />}
            <CardActions>
              <Button disabled>Complet</Button>
            </CardActions>
          </>
        )}

        {state === "closed" && (
          <>
            <CardHead variant="neutral" badge="Closes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <CardActions>
              <Button disabled>Inscriptions closes</Button>
            </CardActions>
            {props.registrationCloseDateTimeLabel && (
              <div className="collective-reg--sub">
                Les inscriptions en ligne sont closes depuis le{" "}
                {props.registrationCloseDateTimeLabel}.
              </div>
            )}
          </>
        )}

        {state === "not_authenticated" && (
          <>
            <CardHead
              variant={props.hasFreeOnlineSlots ? "success" : "neutral"}
              badge={props.hasFreeOnlineSlots ? "Ouvertes" : ""}
            />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <Notice icon={props.icons.info}>
              Les inscriptions sont réservées aux membres connectés.
            </Notice>
          </>
        )}

        {state === "missing_phone" && (
          <>
            <CardHead variant="success" badge="Ouvertes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            {props.badPhoneMessages.map((msg) => (
              <Notice key={msg.slice(0, 40)} variant="warning" icon={props.icons.alert}>
                <span
                  // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-generated HTML from get_bad_phone_message()
                  dangerouslySetInnerHTML={{ __html: msg }}
                />
              </Notice>
            ))}
            <CardActions>
              <Button disabled>S'inscrire</Button>
            </CardActions>
          </>
        )}

        {state === "conditions_not_met" && (
          <>
            <CardHead variant="success" badge="Ouvertes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <ConditionsBlock props={props} />
            <CardActions>
              <Button disabled>Inscription impossible</Button>
            </CardActions>
          </>
        )}

        {state === "suspended" && (
          <>
            <CardHead variant="success" badge="Ouvertes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <Notice variant="warning" icon={props.icons.alert}>
              Votre compte est suspendu jusqu'au {props.suspensionEndDateLabel} suite à un trop
              grand nombre de désinscriptions tardives ou d'absences non justifiées. Vous pourrez
              vous ré-inscrire à nouveau après cette échéance. Si vous pensez que c'est une erreur,
              merci de contacter un administrateur.
            </Notice>
            <CardActions>
              <Button disabled>Inscription impossible</Button>
            </CardActions>
          </>
        )}

        {state === "no_applicable_price" && (
          <>
            <CardHead variant="success" badge="Ouvertes" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <Notice icon={props.icons.info}>
              Les conditions tarifaires actuellement définies pour cette collective ne s'appliquent
              pas à votre profil.
            </Notice>
            <CardActions>
              <Button disabled>Inscription impossible</Button>
            </CardActions>
          </>
        )}

        {state === "is_leader" && (
          <>
            <CardHead variant="info" badge="Vous encadrez" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <div className="collective-reg--sub">
              Vous encadrez cette sortie : la gestion des inscrits est dans le bloc d'administration
              ci-dessous.
            </div>
          </>
        )}

        {state === "registered" && (
          <>
            <CardHead variant="success" badge="Inscrit" />
            <Notice icon={props.icons.info}>Vous participez à cette sortie.</Notice>
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <CardActions>
              <RegActions props={props} onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "payment_to_choose" && (
          <>
            <CardHead variant="warning" badge="Paiement en attente" />
            <Notice icon={props.icons.info}>Votre inscription est en attente de paiement.</Notice>
            {props.paymentChoiceForm && (
              <PaymentItemChoiceForm form={props.paymentChoiceForm} csrfToken={props.csrfToken} />
            )}
            {props.needsLicenseRenewal && <LicenseRenewalNotice props={props} />}
            <CardActions>
              <RegActions props={props} onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "payment_pending" && (
          <>
            <CardHead variant="warning" badge="Paiement en attente" />
            {props.pendingPayments.map((payment) => (
              <Notice key={payment.id} icon={props.icons.info}>
                Votre inscription est en attente du paiement de {payment.amountFormatted} pour «{" "}
                {payment.itemTitle} — {payment.priceTitle} ».
              </Notice>
            ))}
            {props.needsLicenseRenewal && <LicenseRenewalNotice props={props} />}
            <CardActions>
              <RegActions props={props} withPending onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "waiting" && (
          <>
            <CardHead variant="info" badge="Liste d'attente" />
            <Notice icon={props.icons.info}>
              Vous êtes sur la liste d'attente. Vous serez prévenu par e-mail si une place se
              libère.
            </Notice>
            <SlotCounter props={props} barVariant={props.hasFreeSlots ? undefined : "danger"} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <WaitingCounter props={props} />
            <CardActions>
              <RegActions props={props} onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "license_renewal" && (
          <>
            <CardHead variant="warning" badge="À confirmer" />
            <LicenseRenewalNotice props={props} />
            <CardActions>
              <RegActions props={props} onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "co_leader" && (
          <>
            <CardHead variant="success" badge="Inscrit" />
            <Notice icon={props.icons.info}>
              Vous participez en tant que <strong>co-encadrant(e) en formation</strong>.
            </Notice>
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <CardActions>
              <RegActions props={props} onOpenUnregister={openUnregister} />
            </CardActions>
          </>
        )}

        {state === "rejected" && (
          <>
            <CardHead variant="danger" badge="Refusée" />
            <div className="collective-reg--sub">Votre inscription a été refusée.</div>
          </>
        )}

        {state === "unregistered" && (
          <>
            <CardHead variant="neutral" badge="Désinscrit" />
            <div className="collective-reg--sub">
              Vous vous êtes désinscrit. Si vous souhaitez vous réinscrire, contactez l'encadrant.
            </div>
          </>
        )}

        {state === "cancelled" && (
          <>
            <CardHead
              variant={props.statusBadge?.variant ?? "danger"}
              badge={props.statusBadge?.label ?? "Annulée"}
            />
            <Notice variant="warning" icon={props.icons.alert}>
              {props.statusBadge?.variant === "danger"
                ? "Cette sortie a été annulée."
                : "Inscriptions indisponibles actuellement."}
            </Notice>
          </>
        )}

        {state === "past" && (
          <>
            <CardHead variant="neutral" badge="Terminée" />
            <SlotCounter props={props} />
            <ParticipantsSummary props={props} onOpenParticipants={openParticipants} />
            <div className="collective-reg--sub">
              Cette sortie a eu lieu le {props.startDateLabel}.
            </div>
            <ButtonLink variant="text" href={props.backUrl}>
              Voir les prochaines sorties
            </ButtonLink>
          </>
        )}

        {props.showWaitingBlock && !waitingAlreadyShown && (
          <>
            <div className="collective-hr" />
            <WaitingCounter props={props} />
          </>
        )}

        {variant === "drawer" && (
          <>
            <div className="collective-hr" />
            <ParticipantsBody props={props} inDrawer />
            <div className="collective-reg--foot" ref={setFoot} />
          </>
        )}
      </div>
    </DrawerContext.Provider>
  );
}
