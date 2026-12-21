import type {
  EventPagePaymentChoiceForm,
  EventPagePerson,
  EventPageProps,
} from "@/types/eventPage";
import { type ReactNode, useEffect, useState } from "react";

interface ModalShellProps {
  id: string;
  title: string;
  closeIcon: string;
  onClose: () => void;
  children: ReactNode;
}

export function ModalShell({ id, title, closeIcon, onClose, children }: ModalShellProps) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const headingId = `${id}-title`;

  return (
    <dialog id={id} className="collective-modal" open aria-modal="true" aria-labelledby={headingId}>
      <button
        type="button"
        className="collective-modal--veil"
        onClick={onClose}
        aria-label="Fermer la fenêtre"
        tabIndex={-1}
      />
      <div className="collective-modal--panel">
        <div className="collective-modal--handle" aria-hidden="true" />
        <div className="collective-modal--header">
          <h2 id={headingId} className="collective-modal--title">
            {title}
          </h2>
          <button
            type="button"
            className="collective-modal--close"
            onClick={onClose}
            aria-label="Fermer"
          >
            <img src={closeIcon} alt="" />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

function EventSummaryLine({ props }: { props: EventPageProps }) {
  const icon = props.activityIcons[0] ?? props.eventTypeIcon;
  return (
    <div className="collective-modal--event">
      <img src={icon.src} alt="" />
      <div>
        <div className="collective-modal--event-title">{props.title}</div>
        <div className="collective-modal--event-date">{props.dateRangeLabel}</div>
      </div>
    </div>
  );
}

function splitPaymentOptionLabel(label: string): { main: string; detail: string | null } {
  const trimmed = label.trim();
  const match = trimmed.match(/^(.*\S)\s+\(([^()]+)\)$/);
  if (!match) {
    return { main: trimmed, detail: null };
  }
  return { main: match[1], detail: match[2].replace(/;\s+/g, " · ") };
}

interface PaymentChoiceFormProps {
  form: EventPagePaymentChoiceForm;
  csrfToken: string;
  onCancel?: () => void;
}

export function PaymentItemChoiceForm({ form, csrfToken, onCancel }: PaymentChoiceFormProps) {
  const defaultOption = form.options.find((o) => o.checked)?.value ?? form.options[0]?.value ?? "";
  const [selectedValue, setSelectedValue] = useState(defaultOption);

  if (form.options.length === 0) {
    return (
      <div className="collective-notice collective-notice--info">
        <span>
          Les conditions tarifaires actuellement définies pour cette collective ne s'appliquent pas
          à votre profil.
        </span>
      </div>
    );
  }

  return (
    <form
      action={form.actionUrl}
      method="post"
      id="select_payment_item"
      className="collective-choice-form"
    >
      {form.isLeader && <strong>Participer aux frais</strong>}
      {!form.isLeader && form.isFinalizing && <strong>Finaliser l'inscription</strong>}
      {!form.isLeader && (
        <div className="collective-reg--sub">
          L'inscription à un événement vous engage à y participer.
        </div>
      )}

      <input type="hidden" name="csrf_token" value={csrfToken} />

      <div>
        <div className="collective-eyebrow" style={{ marginBottom: 8 }}>
          {form.label}
        </div>
        <ul className="collective-choice-form--options">
          {form.options.map((option) => {
            const isSelected = selectedValue === option.value;
            const { main, detail } = splitPaymentOptionLabel(option.label);
            return (
              <li
                key={option.id}
                className={`collective-choice-form--option${isSelected ? " is-selected" : ""}`}
              >
                <input
                  type="radio"
                  id={option.id}
                  name={option.name}
                  value={option.value}
                  checked={isSelected}
                  required
                  onChange={() => setSelectedValue(option.value)}
                />
                <label htmlFor={option.id}>
                  <span>{main}</span>
                  {detail && <span className="collective-choice-form--meta">{detail}</span>}
                </label>
              </li>
            );
          })}
        </ul>
      </div>

      <div style={form.acceptTermsHidden ? { display: "none" } : undefined}>
        <label className="collective-choice-form--check">
          <input
            type="checkbox"
            name={form.acceptTermsName}
            value="y"
            defaultChecked={form.acceptTermsChecked}
            required={!form.acceptTermsHidden}
          />
          <span>
            J'ai lu et j'accepte les{" "}
            <a href={form.paymentsTermsUrl}>conditions générales de vente</a>.
          </span>
        </label>
      </div>

      {form.guideTermsUrl && !form.isLeader && (
        <label className="collective-choice-form--check">
          <input
            type="checkbox"
            name={form.acceptGuideName ?? undefined}
            value="y"
            defaultChecked={form.acceptGuideChecked}
            required
          />
          <span>
            J'ai lu et j'accepte le{" "}
            <a href={form.guideTermsUrl}>{form.guideTermsTitle ?? "Guide des collectives"}</a>.
          </span>
        </label>
      )}

      <div className="collective-modal--actions">
        {onCancel && (
          <button type="button" className="button button-secondary" onClick={onCancel}>
            Annuler
          </button>
        )}
        <button
          type="submit"
          name={form.submitName}
          value={form.submitLabel}
          className="button button-primary"
        >
          {form.submitLabel}
        </button>
      </div>
    </form>
  );
}

type PaymentChoices =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; form: EventPagePaymentChoiceForm | null };

/** Fetches the prices the member can choose now, when the modal opens. */
function usePaymentChoices(url: string, enabled: boolean) {
  const [choices, setChoices] = useState<PaymentChoices>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: attempt restarts the request
  useEffect(() => {
    if (!enabled) {
      return;
    }
    const controller = new AbortController();
    setChoices({ status: "loading" });
    fetch(url, {
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        return response.json();
      })
      .then((data: { form: EventPagePaymentChoiceForm | null }) =>
        setChoices({ status: "ready", form: data.form }),
      )
      .catch((error: Error) => {
        if (error.name !== "AbortError") {
          setChoices({ status: "error" });
        }
      });
    return () => controller.abort();
  }, [url, enabled, attempt]);

  return { choices, retry: () => setAttempt((n) => n + 1) };
}

interface SelfRegisterModalProps {
  props: EventPageProps;
  waitingList: boolean;
  onClose: () => void;
}

export function SelfRegisterModal({ props, waitingList, onClose }: SelfRegisterModalProps) {
  const isPaidNormal = props.requiresPayment && !waitingList;
  const { choices, retry } = usePaymentChoices(props.paymentChoicesUrl, isPaidNormal);
  const title = waitingList ? "Liste d'attente" : "S'inscrire";

  return (
    <ModalShell
      id={waitingList ? "self-register-waiting-modal" : "self-register-modal"}
      title={title}
      closeIcon={props.icons.close}
      onClose={onClose}
    >
      <EventSummaryLine props={props} />

      {isPaidNormal ? (
        <>
          <div className="collective-notice collective-notice--warn">
            <img src={props.icons.alert} alt="" />
            <span>
              Cet événement est payant ; votre inscription ne sera définitive qu'une fois le
              paiement en ligne effectué. Sauf circonstances exceptionnelles une éventuelle
              désinscription ne donnera lieu à aucun remboursement ; veuillez vous référer aux{" "}
              <a href={props.paymentsTermsUrl}>conditions de vente du club</a>.
            </span>
          </div>
          {choices.status === "loading" && (
            <output className="collective-notice collective-notice--info">
              <img src={props.icons.time} alt="" />
              <span>Chargement des tarifs…</span>
            </output>
          )}
          {choices.status === "error" && (
            <div className="collective-notice collective-notice--warn" role="alert">
              <img src={props.icons.alert} alt="" />
              <span>
                Impossible de charger les tarifs.{" "}
                <button type="button" className="button button-secondary" onClick={retry}>
                  Réessayer
                </button>
              </span>
            </div>
          )}
          {choices.status === "ready" && choices.form && (
            <PaymentItemChoiceForm
              form={choices.form}
              csrfToken={props.csrfToken}
              onCancel={onClose}
            />
          )}
          {choices.status === "ready" && !choices.form && (
            <div className="collective-notice collective-notice--info">
              <img src={props.icons.info} alt="" />
              <span>
                Les conditions tarifaires actuellement définies pour cette collective ne
                s'appliquent pas à votre profil.
              </span>
            </div>
          )}
        </>
      ) : (
        <form action={props.selfRegisterUrl} method="post" className="collective-choice-form">
          <input type="hidden" name="csrf_token" value={props.csrfToken} />

          <div className="collective-notice collective-notice--warn">
            <img src={props.icons.alert} alt="" />
            <span>
              {waitingList
                ? "L'inscription à la liste d'attente vous engage à y participer si vous êtes sélectionné(e)."
                : "L'inscription à un événement vous engage à y participer."}
            </span>
          </div>

          {waitingList && (
            <ul className="collective-modal--list">
              <li>
                Vous pourrez être sélectionné(e) automatiquement jusqu'à la fin de la période
                d'inscription si un participant est désinscrit, puis manuellement par l'encadrant
                ensuite.
              </li>
              <li>
                Il est possible de s'inscrire à plusieurs listes d'attente simultanées ; si vous
                êtes sélectionné(e) pour l'une d'entre elles, les autres inscriptions seront
                automatiquement annulées.
              </li>
            </ul>
          )}

          {props.guideTermsUrl && (
            <label className="collective-choice-form--check">
              <input type="checkbox" required />
              <span>
                J'ai lu et j'accepte le{" "}
                <a href={props.guideTermsUrl}>{props.guideTermsTitle ?? "Guide des collectives"}</a>
                .
              </span>
            </label>
          )}

          <div className="collective-modal--actions">
            <button type="button" className="button button-secondary" onClick={onClose}>
              Annuler
            </button>
            <input
              type="submit"
              id="submitSelfRegister"
              value={waitingList ? "Rejoindre la liste d'attente" : "Confirmer"}
              className="button button-primary"
            />
          </div>
        </form>
      )}
    </ModalShell>
  );
}

interface SelfUnregisterModalProps {
  props: EventPageProps;
  onClose: () => void;
}

export function SelfUnregisterModal({ props, onClose }: SelfUnregisterModalProps) {
  return (
    <ModalShell
      id="self-unregister-modal"
      title="Confirmation de désinscription"
      closeIcon={props.icons.close}
      onClose={onClose}
    >
      <EventSummaryLine props={props} />
      <form action={props.selfUnregisterUrl} method="post" className="collective-choice-form">
        <input type="hidden" name="csrf_token" value={props.csrfToken} />

        {props.isLateUnregister ? (
          <div className="collective-notice collective-notice--warn">
            <img src={props.icons.alert} alt="" />
            <span>
              <strong>Votre désinscription est tardive</strong> ; n'oubliez pas de prévenir
              l'encadrant bénévole car celle-ci peut bouleverser le bon déroulement de la
              collective.{" "}
              {props.enableSanctions &&
                "Comme indiqué dans le Guide des Collectives, une nouvelle désinscription non anticipée pourra entraîner une suspension temporaire de votre compte."}
            </span>
          </div>
        ) : (
          <div className="collective-notice collective-notice--info">
            <img src={props.icons.info} alt="" />
            <span>
              Nous vous rappelons qu'une inscription vous engage. Dans la mesure du possible,
              inscrivez-vous uniquement lorsque vous êtes sûr(e) de pouvoir être présent(e).
            </span>
          </div>
        )}

        <div className="collective-reg--sub">
          Si vous avez payé des frais, ceux-ci ne vous seront pas remboursés conformément aux CGV.
        </div>

        <div>
          <label className="collective-eyebrow" htmlFor="unregister-reason">
            Message pour l'encadrant (facultatif)
          </label>
          <textarea
            id="unregister-reason"
            name="reason"
            className="collective-modal--textarea"
            placeholder="Justification pour les encadrants..."
            rows={4}
          />
        </div>

        <div className="collective-modal--actions">
          <button
            type="button"
            id="cancelSelfUnregister"
            className="button button-secondary"
            onClick={onClose}
          >
            Annuler
          </button>
          <input
            type="submit"
            id="submitSelfUnregister"
            value="Confirmer"
            className="button button-danger collective-modal--danger-btn"
          />
        </div>
      </form>
    </ModalShell>
  );
}

function MemberChip({ person }: { person: EventPagePerson }) {
  return (
    <div className="collective-modal--member">
      <img src={person.avatarUrl} alt="" />
      {person.profileUrl ? (
        <a href={person.profileUrl}>{person.name}</a>
      ) : (
        <span>{person.name}</span>
      )}
    </div>
  );
}

interface ParticipantsModalProps {
  props: EventPageProps;
  onClose: () => void;
}

export function ParticipantsModal({ props, onClose }: ParticipantsModalProps) {
  return (
    <ModalShell
      id="participants-modal"
      title="Participants"
      closeIcon={props.icons.close}
      onClose={onClose}
    >
      {props.leaders.length > 0 && (
        <>
          <div className="collective-eyebrow">Encadrement</div>
          <div className="collective-modal--people-grid">
            {props.leaders.map((leader) => (
              <div className="collective-person" key={leader.id}>
                <img className="collective-person--avatar" src={leader.avatarUrl} alt="" />
                <div className="collective-person--body">
                  {leader.profileUrl ? (
                    <a className="collective-person--name" href={leader.profileUrl}>
                      {leader.name}
                    </a>
                  ) : (
                    <div className="collective-person--name">{leader.name}</div>
                  )}
                  <div className="collective-person--role">{leader.role}</div>
                </div>
              </div>
            ))}
          </div>
          <div className="collective-hr" />
        </>
      )}

      <div className="collective-modal--people-head">
        <span className="collective-eyebrow">Inscrits</span>
        <span className="collective-reg--sub">
          {props.takenSlots} / {props.numSlots}
        </span>
      </div>
      {props.participants.length > 0 ? (
        <div className="collective-modal--people-grid collective-modal--people-grid--compact">
          {props.participants.map((p) => (
            <MemberChip key={p.id} person={p} />
          ))}
        </div>
      ) : (
        <div className="collective-reg--sub">Personne pour l'instant.</div>
      )}

      {(props.numWaitingList > 0 || props.waitingParticipants.length > 0) && (
        <>
          <div className="collective-hr" />
          <div className="collective-modal--people-head">
            <span className="collective-eyebrow">Liste d'attente</span>
            <span className="collective-reg--sub">
              {props.waitingParticipants.length} / {props.numWaitingList} places
            </span>
          </div>
          {props.waitingParticipants.length > 0 ? (
            <div className="collective-modal--people-grid collective-modal--people-grid--compact">
              {props.waitingParticipants.map((p) => (
                <MemberChip key={p.id} person={p} />
              ))}
            </div>
          ) : (
            <div className="collective-reg--sub">Personne pour l'instant.</div>
          )}
        </>
      )}
    </ModalShell>
  );
}
