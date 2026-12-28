import { Button, ButtonLink } from "@/components/ui/Button";
import { formatCountdown } from "@/islands/EventPage/RegistrationCard";
import type { DrawerView } from "@/islands/EventPage/RegistrationDrawer";
import type { EventPageProps } from "@/types/eventPage";

interface MobileStickyBarProps {
  props: EventPageProps;
  onOpenDrawer: (view: DrawerView) => void;
}

type Tone = "success" | "warning" | "danger";

function freeSlotsLabel(props: EventPageProps): string {
  if (props.onlineFreeSlots === 0) {
    return "Complet";
  }
  return `${props.onlineFreeSlots} place${props.onlineFreeSlots > 1 ? "s" : ""}`;
}

/** Where the member stands, in a few words. */
function barTitle(props: EventPageProps): [string, Tone?] {
  switch (props.cardState) {
    case "open":
    case "not_authenticated":
      return [freeSlotsLabel(props)];
    case "not_yet_open":
      return [
        props.countdownSeconds !== null
          ? "Ouverture"
          : `Ouvre le ${props.registrationOpenDateShort}`,
      ];
    case "waiting_list_only":
      return ["Sélection"];
    case "full":
    case "full_waiting_list_open":
      return ["Complet"];
    case "online_quota_reached":
      return ["Quota en ligne atteint"];
    case "closed":
      return ["Inscriptions closes"];
    case "no_online_registration":
      return ["Inscription hors ligne"];
    case "is_leader":
      return ["Vous encadrez"];
    case "registered":
    case "co_leader":
      return ["Vous êtes inscrit", "success"];
    case "waiting":
      return ["En liste d'attente"];
    case "payment_pending":
      return ["À payer", "warning"];
    case "payment_to_choose":
      return ["Tarif à choisir", "warning"];
    case "license_renewal":
      return ["Licence à renouveler", "warning"];
    case "missing_phone":
      return ["Numéro invalide", "warning"];
    case "conditions_not_met":
      return ["Conditions non remplies", "warning"];
    case "no_applicable_price":
      return ["Aucun tarif pour votre profil", "warning"];
    case "suspended":
      return ["Compte suspendu", "danger"];
    case "rejected":
      return ["Inscription refusée", "danger"];
    case "unregistered":
      return ["Vous êtes désinscrit"];
    case "cancelled":
      return props.statusBadge?.variant === "warning"
        ? [props.statusBadge.label, "warning"]
        : ["Sortie annulée", "danger"];
    case "past":
      return ["Sortie terminée"];
  }
}

/** The one thing the member can do now, if any. */
function BarAction({ props, onOpenDrawer }: MobileStickyBarProps) {
  const firstPayment = props.pendingPayments[0];
  switch (props.cardState) {
    case "open":
      return <Button onClick={() => onOpenDrawer("register")}>S'inscrire</Button>;
    case "waiting_list_only":
    case "full_waiting_list_open":
      return (
        <Button variant="secondary" onClick={() => onOpenDrawer("register_waiting")}>
          Liste d'attente
        </Button>
      );
    case "not_yet_open":
      return props.countdownSeconds === null ? null : (
        <Button
          variant="secondary"
          className="registration-countdown-button"
          onClick={() => onOpenDrawer("summary")}
        >
          Dans {formatCountdown(props.countdownSeconds)}
        </Button>
      );
    case "payment_pending":
      return firstPayment ? <ButtonLink href={firstPayment.payUrl}>Payer</ButtonLink> : null;
    case "payment_to_choose":
      return <Button onClick={() => onOpenDrawer("summary")}>Finaliser</Button>;
    case "not_authenticated":
      return <ButtonLink href={props.loginUrl}>Se connecter</ButtonLink>;
    case "missing_phone":
      return <Button onClick={() => onOpenDrawer("summary")}>Corriger</Button>;
    default:
      return null;
  }
}

/**
 * Bar fixed at the bottom of the page on phones. The left part shows who is
 * registered and opens the registration drawer; the button is the action of the
 * moment.
 */
export function MobileStickyBar({ props, onOpenDrawer }: MobileStickyBarProps) {
  const [title, tone] = barTitle(props);
  const count =
    props.takenSlots === 0
      ? "Aucun inscrit"
      : `${props.takenSlots} inscrit${props.takenSlots > 1 ? "s" : ""}`;

  return (
    <div className="collective-sticky-bar" aria-label="Action principale d'inscription">
      <button
        type="button"
        className="collective-sticky-bar--people"
        aria-haspopup="dialog"
        onClick={() => onOpenDrawer("summary")}
      >
        {props.participants.length > 0 && (
          <span className="collective-sticky-bar--avatars" aria-hidden="true">
            {props.participants.slice(0, 3).map((person) => (
              <img key={person.id} src={person.avatarUrl} alt="" />
            ))}
          </span>
        )}
        <span className="collective-sticky-bar--meta">
          <span className={`collective-sticky-bar--title${tone ? ` is-${tone}` : ""}`}>
            {title}
          </span>
          <span className="collective-sticky-bar--count">
            {count} <span className="pi pi-chevron-up" aria-hidden="true" />
          </span>
        </span>
      </button>
      <div className="collective-sticky-bar--action">
        <BarAction props={props} onOpenDrawer={onOpenDrawer} />
      </div>
    </div>
  );
}
