import { PaymentItemChoiceForm } from "@/islands/EventPage/EventPageModals";
import type { EventPageProps } from "@/types/eventPage";
import { useEffect, useState } from "react";

export type EventModalType = null | "register" | "register_waiting" | "unregister" | "participants";

interface RegistrationCardProps {
  props: EventPageProps;
  onOpenModal: (modal: EventModalType) => void;
}

function CardHead({
  variant,
  badge,
}: {
  variant: "info" | "success" | "warning" | "danger" | "neutral";
  badge: string;
}) {
  return (
    <div className="collective-reg--top">
      <h2 className="collective-section-title collective-reg--title">Inscription</h2>
      {badge && <span className={`collective-badge collective-badge--${variant}`}>{badge}</span>}
    </div>
  );
}

function SlotCounter({
  props,
  barVariant,
}: { props: EventPageProps; barVariant?: "warn" | "full" }) {
  const pct =
    props.numSlots === 0 ? 0 : Math.min(100, Math.floor((props.takenSlots * 100) / props.numSlots));
  return (
    <div>
      <div className="collective-reg--count">
        <b>
          {props.takenSlots} / {props.numSlots}
        </b>
        <span>inscrits</span>
      </div>
      <div
        className={`collective-progress${barVariant ? ` collective-progress--${barVariant}` : ""}`}
      >
        <i style={{ width: `${pct}%` }} />
      </div>
      {props.pendingCount > 0 && (
        <div className="collective-reg--sub">dont {props.pendingCount} en attente de paiement</div>
      )}
    </div>
  );
}

function WaitingCounter({ props }: { props: EventPageProps }) {
  const count = props.waitingParticipants.length;
  const max = props.numWaitingList;
  const pct = max === 0 ? 0 : Math.min(100, Math.floor((count * 100) / max));
  const barVariant = props.hasFreeWaitingSlots ? "warn" : "full";
  return (
    <div>
      <div className="collective-reg--wait">
        <span>Liste d'attente</span>
        <span className="collective-muted">
          {count} / {max} places
        </span>
      </div>
      <div className={`collective-progress collective-progress--${barVariant}`}>
        <i style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function AvatarStack({
  props,
  onOpenParticipants,
}: {
  props: EventPageProps;
  onOpenParticipants: () => void;
}) {
  const emptyKeys = Array.from({ length: props.emptySlotsToShow }, (_, i) => i);
  const hasPeople = props.participants.length > 0 || props.waitingParticipants.length > 0;
  return (
    <div className="collective-reg--participants">
      <div className="collective-stack">
        {props.participants.slice(0, 6).map((p) => (
          <img
            key={p.id}
            className="collective-stack--av"
            src={p.avatarUrl}
            alt={p.name}
            title={p.name}
          />
        ))}
        {emptyKeys.map((k) => (
          <span key={`slot-${k}`} className="collective-stack--slot" aria-hidden="true" />
        ))}
      </div>
      {hasPeople && (
        <button type="button" className="collective-link-btn" onClick={onOpenParticipants}>
          Voir tout
        </button>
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
      <div className="collective-notice collective-notice--warn">
        <img src={props.icons.alert} alt="" />
        <span>
          Votre licence va expirer avant la fin de l'événement; votre demande d'inscription a été
          prise en compte, mais ne sera confirmée qu'une fois le renouvellement effectif. Si vous
          venez de renouveler votre licence, merci de resynchroniser vos informations FFCAM via le
          bouton ci-dessous.
        </span>
      </div>
      <button type="submit" className="button button-secondary">
        <img className="icon" src={props.icons.ribbon} alt="" /> Resynchroniser mes informations
        FFCAM
      </button>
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
            <a className="button button-primary" href={payment.payUrl}>
              <img className="icon invert-color" src={props.icons.card} alt="" /> Procéder au
              paiement
            </a>
            {payment.isSubmittedToProcessor && (
              <a className="button button-secondary" href={payment.payUrl}>
                <img className="icon" src={props.icons.refresh} alt="" /> Vérifier mon paiement
              </a>
            )}
          </div>
        ))}
      {props.canUnregister && (
        <button type="button" className="button button-danger" onClick={onOpenUnregister}>
          <img className="icon" src={props.icons.exit} alt="" /> Se désinscrire
        </button>
      )}
    </div>
  );
}

export function RegistrationCard({ props, onOpenModal }: RegistrationCardProps) {
  const state = props.cardState;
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
    <div className="collective-card collective-reg subscriptions" id="registration-card">
      {state === "no_online_registration" && (
        <>
          <CardHead variant="neutral" badge="Hors ligne" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>Pas d'inscription en ligne pour cette sortie. Contactez l'encadrant.</span>
          </div>
        </>
      )}

      {state === "not_yet_open" && (
        <>
          <CardHead variant="info" badge="Bientôt" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <button
            type="button"
            className="button button-primary registration-countdown-button"
            disabled
          >
            {props.countdownSeconds === null
              ? `Ouverture le ${props.registrationOpenDateShort}`
              : `Ouverture dans ${formatCountdown(props.countdownSeconds)}`}
          </button>
          {props.countdownSeconds !== null && <OpeningPreview props={props} />}
          {props.registrationOpenRangeLabel && (
            <div className="collective-reg--sub">
              Les inscriptions en ligne sont possibles {props.registrationOpenRangeLabel}.
            </div>
          )}
          {props.upcomingPriceChoices.length > 0 && (
            <div className="collective-notice collective-notice--info">
              <img src={props.icons.info} alt="" />
              <span>
                Cet événement sera payant ; sous réserve de changement, les tarifs suivants vous
                seront proposés :
                <ul className="collective-reg--price-preview">
                  {props.upcomingPriceChoices.map((choice) => (
                    <li key={choice}>{choice}</li>
                  ))}
                </ul>
              </span>
            </div>
          )}
          <ConditionsBlock props={props} />
        </>
      )}

      {state === "open" && (
        <>
          <CardHead variant="success" badge="Ouvertes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-reg--availability">
            {props.onlineFreeSlots} place{pluralOnline} disponible{pluralOnline} en ligne
          </div>
          <button type="button" className="button button-primary" onClick={openRegister}>
            S'inscrire
          </button>
          <DeadlineLine props={props} />
          <ConditionsBlock props={props} />
        </>
      )}

      {state === "online_quota_reached" && (
        <>
          <CardHead variant="warning" badge="Quota en ligne atteint" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <button type="button" className="button button-primary" disabled>
            S'inscrire
          </button>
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
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <WaitingCounter props={props} />
          <button type="button" className="button button-secondary" onClick={openWaiting}>
            S'inscrire à la liste d'attente
          </button>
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
          <SlotCounter props={props} barVariant="full" />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <WaitingCounter props={props} />
          <button type="button" className="button button-secondary" onClick={openWaiting}>
            S'inscrire à la liste d'attente
          </button>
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
          <SlotCounter props={props} barVariant="full" />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          {props.showWaitingBlock && <WaitingCounter props={props} />}
          <button type="button" className="button button-primary" disabled>
            Complet
          </button>
        </>
      )}

      {state === "closed" && (
        <>
          <CardHead variant="neutral" badge="Closes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <button type="button" className="button button-primary" disabled>
            Inscriptions closes
          </button>
          {props.registrationCloseDateTimeLabel && (
            <div className="collective-reg--sub">
              Les inscriptions en ligne sont closes depuis le {props.registrationCloseDateTimeLabel}
              .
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
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>Les inscriptions sont réservées aux membres connectés.</span>
          </div>
        </>
      )}

      {state === "missing_phone" && (
        <>
          <CardHead variant="success" badge="Ouvertes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          {props.badPhoneMessages.map((msg) => (
            <div key={msg.slice(0, 40)} className="collective-notice collective-notice--warn">
              <img src={props.icons.alert} alt="" />
              <span
                // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-generated HTML from get_bad_phone_message()
                dangerouslySetInnerHTML={{ __html: msg }}
              />
            </div>
          ))}
          <button type="button" className="button button-primary" disabled>
            S'inscrire
          </button>
        </>
      )}

      {state === "conditions_not_met" && (
        <>
          <CardHead variant="success" badge="Ouvertes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <ConditionsBlock props={props} />
          <button type="button" className="button button-primary" disabled>
            Inscription impossible
          </button>
        </>
      )}

      {state === "suspended" && (
        <>
          <CardHead variant="success" badge="Ouvertes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-notice collective-notice--warn">
            <img src={props.icons.alert} alt="" />
            <span>
              Votre compte est suspendu jusqu'au {props.suspensionEndDateLabel} suite à un trop
              grand nombre de désinscriptions tardives ou d'absences non justifiées. Vous pourrez
              vous ré-inscrire à nouveau après cette échéance. Si vous pensez que c'est une erreur,
              merci de contacter un administrateur.
            </span>
          </div>
          <button type="button" className="button button-primary" disabled>
            Inscription impossible
          </button>
        </>
      )}

      {state === "no_applicable_price" && (
        <>
          <CardHead variant="success" badge="Ouvertes" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>
              Les conditions tarifaires actuellement définies pour cette collective ne s'appliquent
              pas à votre profil.
            </span>
          </div>
          <button type="button" className="button button-primary" disabled>
            Inscription impossible
          </button>
        </>
      )}

      {state === "is_leader" && (
        <>
          <CardHead variant="info" badge="Vous encadrez" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-reg--sub">
            Vous encadrez cette sortie : la gestion des inscrits est dans le bloc d'administration
            ci-dessous.
          </div>
        </>
      )}

      {state === "registered" && (
        <>
          <CardHead variant="success" badge="Inscrit" />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>Vous participez à cette sortie.</span>
          </div>
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <RegActions props={props} onOpenUnregister={openUnregister} />
        </>
      )}

      {state === "payment_to_choose" && (
        <>
          <CardHead variant="warning" badge="Paiement en attente" />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>Votre inscription est en attente de paiement.</span>
          </div>
          {props.paymentChoiceForm && (
            <PaymentItemChoiceForm form={props.paymentChoiceForm} csrfToken={props.csrfToken} />
          )}
          {props.needsLicenseRenewal && <LicenseRenewalNotice props={props} />}
          <RegActions props={props} onOpenUnregister={openUnregister} />
        </>
      )}

      {state === "payment_pending" && (
        <>
          <CardHead variant="warning" badge="Paiement en attente" />
          {props.pendingPayments.map((payment) => (
            <div key={payment.id} className="collective-notice collective-notice--info">
              <img src={props.icons.info} alt="" />
              <span>
                Votre inscription est en attente du paiement de {payment.amountFormatted} pour «{" "}
                {payment.itemTitle} — {payment.priceTitle} ».
              </span>
            </div>
          ))}
          {props.needsLicenseRenewal && <LicenseRenewalNotice props={props} />}
          <RegActions props={props} withPending onOpenUnregister={openUnregister} />
        </>
      )}

      {state === "waiting" && (
        <>
          <CardHead variant="info" badge="Liste d'attente" />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>
              Vous êtes sur la liste d'attente. Vous serez prévenu par e-mail si une place se
              libère.
            </span>
          </div>
          <SlotCounter props={props} barVariant={props.hasFreeSlots ? undefined : "full"} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <WaitingCounter props={props} />
          <RegActions props={props} onOpenUnregister={openUnregister} />
        </>
      )}

      {state === "license_renewal" && (
        <>
          <CardHead variant="warning" badge="À confirmer" />
          <LicenseRenewalNotice props={props} />
          <RegActions props={props} onOpenUnregister={openUnregister} />
        </>
      )}

      {state === "co_leader" && (
        <>
          <CardHead variant="success" badge="Inscrit" />
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>
              Vous participez en tant que <strong>co-encadrant(e) en formation</strong>.
            </span>
          </div>
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <RegActions props={props} onOpenUnregister={openUnregister} />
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
          <div className="collective-notice collective-notice--warn">
            <img src={props.icons.alert} alt="" />
            <span>
              {props.statusBadge?.variant === "danger"
                ? "Cette sortie a été annulée."
                : "Inscriptions indisponibles actuellement."}
            </span>
          </div>
        </>
      )}

      {state === "past" && (
        <>
          <CardHead variant="neutral" badge="Terminée" />
          <SlotCounter props={props} />
          <AvatarStack props={props} onOpenParticipants={openParticipants} />
          <div className="collective-reg--sub">
            Cette sortie a eu lieu le {props.startDateLabel}.
          </div>
          <a className="collective-link-btn" href={props.backUrl}>
            Voir les prochaines sorties
          </a>
        </>
      )}

      {props.showWaitingBlock && !waitingAlreadyShown && (
        <>
          <div className="collective-hr" />
          <WaitingCounter props={props} />
        </>
      )}
    </div>
  );
}

export function MobileStickyBar({ props, onOpenModal }: RegistrationCardProps) {
  const state = props.cardState;
  const pluralOnline = props.onlineFreeSlots > 1 ? "s" : "";

  let title = `${props.takenSlots} / ${props.numSlots} inscrits`;
  let subtitle: string | null = null;
  if (state === "open") {
    title = `${props.onlineFreeSlots} place${pluralOnline} disponible${pluralOnline}`;
    subtitle = props.registrationCloseDateShort
      ? `jusqu'au ${props.registrationCloseDateShort}`
      : null;
  } else if (state === "not_yet_open" && props.countdownSeconds !== null) {
    title = "Ouverture des inscriptions";
    subtitle = `${props.takenSlots} / ${props.numSlots} inscrits`;
  } else if (state === "payment_pending") {
    title = "Paiement en attente";
    subtitle = "Finalisez votre règlement";
  } else if (state === "payment_to_choose") {
    title = "Tarif à choisir";
    subtitle = "Finalisez votre inscription";
  } else if (state === "waiting_list_only" || state === "full_waiting_list_open") {
    title = "Liste d'attente";
    subtitle = `${props.waitingParticipants.length} / ${props.numWaitingList} places`;
  } else if (state === "registered") {
    title = "Inscrit";
    subtitle = `${props.takenSlots} / ${props.numSlots} inscrits`;
  } else if (state === "waiting") {
    title = "En liste d'attente";
    subtitle = `${props.waitingParticipants.length} / ${props.numWaitingList} places`;
  } else if (state === "full") {
    title = "Complet";
    subtitle = `${props.takenSlots} / ${props.numSlots} inscrits`;
  } else if (state === "closed") {
    title = "Inscriptions closes";
    subtitle = `${props.takenSlots} / ${props.numSlots} inscrits`;
  } else if (state === "cancelled") {
    title = props.statusBadge?.label ?? "Annulée";
  } else if (state === "past") {
    title = "Terminée";
    subtitle = `${props.takenSlots} / ${props.numSlots} inscrits`;
  }

  const firstPayment = props.pendingPayments[0];

  return (
    <div className="collective-sticky-bar" aria-label="Action principale d'inscription">
      <div className="collective-sticky-bar--meta">
        <div className="collective-sticky-bar--title">{title}</div>
        {subtitle && <div className="collective-sticky-bar--sub">{subtitle}</div>}
      </div>
      <div className="collective-sticky-bar--action">
        {state === "open" ? (
          <button
            type="button"
            className="button button-primary"
            onClick={() => onOpenModal("register")}
          >
            S'inscrire
          </button>
        ) : state === "waiting_list_only" || state === "full_waiting_list_open" ? (
          <button
            type="button"
            className="button button-secondary"
            onClick={() => onOpenModal("register_waiting")}
          >
            Liste d'attente
          </button>
        ) : state === "not_yet_open" && props.countdownSeconds !== null ? (
          <button
            type="button"
            className="button button-primary registration-countdown-button"
            disabled
          >
            Dans {formatCountdown(props.countdownSeconds)}
          </button>
        ) : state === "payment_pending" && firstPayment ? (
          <a className="button button-primary" href={firstPayment.payUrl}>
            Payer
          </a>
        ) : state === "payment_to_choose" ? (
          <a className="button button-primary" href="#registration-card">
            Finaliser
          </a>
        ) : state === "full" ? (
          <button type="button" className="button button-primary" disabled>
            Complet
          </button>
        ) : state === "closed" ? (
          <button type="button" className="button button-primary" disabled>
            Closes
          </button>
        ) : (
          <a className="button button-secondary" href="#registration-card">
            Voir
          </a>
        )}
      </div>
    </div>
  );
}
