import { Button } from "@/components/ui/Button";
import { Checkbox } from "@/components/ui/Checkbox";
import { ChoiceCard } from "@/components/ui/ChoiceCard";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { Sheet, SheetActions } from "@/components/ui/Sheet";
import { Textarea } from "@/components/ui/TextInput";
import type {
  EventPagePaymentChoiceForm,
  EventPagePerson,
  EventPageProps,
} from "@/types/eventPage";
import { useEffect, useState } from "react";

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

interface GuideCheckboxProps {
  url: string;
  title: string | null;
  /** Only the payment form sends it. */
  name?: string;
  defaultChecked?: boolean;
}

function GuideCheckbox({ url, title, name, defaultChecked }: GuideCheckboxProps) {
  return (
    <Checkbox
      name={name}
      defaultChecked={defaultChecked}
      required
      label={
        <>
          J'ai lu et j'accepte le <a href={url}>{title ?? "Guide des collectives"}</a>.
        </>
      }
    />
  );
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
      <Notice>
        Les conditions tarifaires actuellement définies pour cette collective ne s'appliquent pas à
        votre profil.
      </Notice>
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

      <fieldset className="collective-choice-form--options">
        <legend className="collective-eyebrow">{form.label}</legend>
        {form.options.map((option) => {
          const { main, detail } = splitPaymentOptionLabel(option.label);
          return (
            <ChoiceCard
              key={option.id}
              id={option.id}
              name={option.name}
              value={option.value}
              checked={selectedValue === option.value}
              required
              onChange={setSelectedValue}
              label={
                <>
                  {main}
                  {detail && <span className="collective-choice-form--meta">{detail}</span>}
                </>
              }
            />
          );
        })}
      </fieldset>

      {form.acceptTermsHidden ? (
        form.acceptTermsChecked && <input type="hidden" name={form.acceptTermsName} value="y" />
      ) : (
        <Checkbox
          name={form.acceptTermsName}
          defaultChecked={form.acceptTermsChecked}
          required
          label={
            <>
              J'ai lu et j'accepte les{" "}
              <a href={form.paymentsTermsUrl}>conditions générales de vente</a>.
            </>
          }
        />
      )}

      {form.guideTermsUrl && !form.isLeader && (
        <GuideCheckbox
          name={form.acceptGuideName ?? undefined}
          defaultChecked={form.acceptGuideChecked}
          url={form.guideTermsUrl}
          title={form.guideTermsTitle}
        />
      )}

      <SheetActions>
        {onCancel && (
          <Button variant="secondary" onClick={onCancel}>
            Annuler
          </Button>
        )}
        <Button type="submit" name={form.submitName} value={form.submitLabel}>
          {form.submitLabel}
        </Button>
      </SheetActions>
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

interface SelfRegisterBodyProps {
  props: EventPageProps;
  waitingList: boolean;
  onClose: () => void;
}

function SelfRegisterBody({ props, waitingList, onClose }: SelfRegisterBodyProps) {
  const isPaidNormal = props.requiresPayment && !waitingList;
  const { choices, retry } = usePaymentChoices(props.paymentChoicesUrl, isPaidNormal);

  return (
    <>
      <EventSummaryLine props={props} />

      {isPaidNormal ? (
        <>
          <Notice variant="warning" icon={props.icons.alert}>
            Cet événement est payant ; votre inscription ne sera définitive qu'une fois le paiement
            en ligne effectué. Sauf circonstances exceptionnelles une éventuelle désinscription ne
            donnera lieu à aucun remboursement ; veuillez vous référer aux{" "}
            <a href={props.paymentsTermsUrl}>conditions de vente du club</a>.
          </Notice>
          {choices.status === "loading" && (
            <Notice live="status" icon={props.icons.time}>
              Chargement des tarifs…
            </Notice>
          )}
          {choices.status === "error" && (
            <Notice variant="warning" live="alert" icon={props.icons.alert}>
              Impossible de charger les tarifs.{" "}
              <Button variant="secondary" compact onClick={retry}>
                Réessayer
              </Button>
            </Notice>
          )}
          {choices.status === "ready" && choices.form && (
            <PaymentItemChoiceForm
              form={choices.form}
              csrfToken={props.csrfToken}
              onCancel={onClose}
            />
          )}
          {choices.status === "ready" && !choices.form && (
            <Notice icon={props.icons.info}>
              Les conditions tarifaires actuellement définies pour cette collective ne s'appliquent
              pas à votre profil.
            </Notice>
          )}
        </>
      ) : (
        <form action={props.selfRegisterUrl} method="post" className="collective-choice-form">
          <input type="hidden" name="csrf_token" value={props.csrfToken} />

          <Notice variant="warning" icon={props.icons.alert}>
            {waitingList
              ? "L'inscription à la liste d'attente vous engage à y participer si vous êtes sélectionné(e)."
              : "L'inscription à un événement vous engage à y participer."}
          </Notice>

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
            <GuideCheckbox url={props.guideTermsUrl} title={props.guideTermsTitle} />
          )}

          <SheetActions>
            <Button variant="secondary" onClick={onClose}>
              Annuler
            </Button>
            <Button type="submit" id="submitSelfRegister">
              {waitingList ? "Rejoindre la liste d'attente" : "Confirmer"}
            </Button>
          </SheetActions>
        </form>
      )}
    </>
  );
}

interface SelfUnregisterBodyProps {
  props: EventPageProps;
  onClose: () => void;
}

function SelfUnregisterBody({ props, onClose }: SelfUnregisterBodyProps) {
  return (
    <>
      <EventSummaryLine props={props} />
      <form action={props.selfUnregisterUrl} method="post" className="collective-choice-form">
        <input type="hidden" name="csrf_token" value={props.csrfToken} />

        {props.isLateUnregister ? (
          <Notice variant="warning" icon={props.icons.alert}>
            <strong>Votre désinscription est tardive</strong> ; n'oubliez pas de prévenir
            l'encadrant bénévole car celle-ci peut bouleverser le bon déroulement de la collective.{" "}
            {props.enableSanctions &&
              "Comme indiqué dans le Guide des Collectives, une nouvelle désinscription non anticipée pourra entraîner une suspension temporaire de votre compte."}
          </Notice>
        ) : (
          <Notice icon={props.icons.info}>
            Nous vous rappelons qu'une inscription vous engage. Dans la mesure du possible,
            inscrivez-vous uniquement lorsque vous êtes sûr(e) de pouvoir être présent(e).
          </Notice>
        )}

        <div className="collective-reg--sub">
          Si vous avez payé des frais, ceux-ci ne vous seront pas remboursés conformément aux CGV.
        </div>

        <Field id="unregister-reason" label="Message pour l'encadrant (facultatif)">
          <Textarea name="reason" placeholder="Justification pour les encadrants..." rows={4} />
        </Field>

        <SheetActions>
          <Button variant="secondary" id="cancelSelfUnregister" onClick={onClose}>
            Annuler
          </Button>
          <Button type="submit" variant="destructive" id="submitSelfUnregister">
            Confirmer
          </Button>
        </SheetActions>
      </form>
    </>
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

interface ParticipantsBodyProps {
  props: EventPageProps;
  /** The drawer leaves out the leaders, already on the page, and the count, already above. */
  inDrawer?: boolean;
}

export function ParticipantsBody({ props, inDrawer = false }: ParticipantsBodyProps) {
  return (
    <>
      {!inDrawer && (props.leaders.length > 0 || props.coleaders.length > 0) && (
        <>
          <div className="collective-eyebrow">Encadrement</div>
          <div className="collective-modal--people-grid">
            {[...props.leaders, ...props.coleaders].map((leader) => (
              <div className="collective-person" key={`${leader.role}-${leader.id}`}>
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
        <span className="collective-eyebrow">{inDrawer ? "Participants" : "Inscrits"}</span>
        {!inDrawer && (
          <span className="collective-reg--sub">
            {props.takenSlots} / {props.numSlots}
          </span>
        )}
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
    </>
  );
}

/** Content of the registration modals, shared by the dialogs and the mobile drawer. */
export type ModalView = "register" | "register_waiting" | "unregister" | "participants";

export const MODAL_TITLES: Record<ModalView, string> = {
  register: "S'inscrire",
  register_waiting: "Liste d'attente",
  unregister: "Confirmation de désinscription",
  participants: "Participants",
};

const MODAL_IDS: Record<ModalView, string> = {
  register: "self-register-modal",
  register_waiting: "self-register-waiting-modal",
  unregister: "self-unregister-modal",
  participants: "participants-modal",
};

interface ModalBodyProps {
  view: ModalView;
  props: EventPageProps;
  onClose: () => void;
}

export function ModalBody({ view, props, onClose }: ModalBodyProps) {
  switch (view) {
    case "register":
      return <SelfRegisterBody props={props} waitingList={false} onClose={onClose} />;
    case "register_waiting":
      return <SelfRegisterBody props={props} waitingList={true} onClose={onClose} />;
    case "unregister":
      return <SelfUnregisterBody props={props} onClose={onClose} />;
    case "participants":
      return <ParticipantsBody props={props} />;
  }
}

/** A registration modal as a dialog (bottom sheet on phones). */
export function EventModal({ view, props, onClose }: ModalBodyProps) {
  return (
    <Sheet id={MODAL_IDS[view]} title={MODAL_TITLES[view]} onClose={onClose}>
      <ModalBody view={view} props={props} onClose={onClose} />
    </Sheet>
  );
}
