import { AddToCalendarMenu } from "@/islands/EventPage/AddToCalendarMenu";
import {
  ParticipantsModal,
  SelfRegisterModal,
  SelfUnregisterModal,
} from "@/islands/EventPage/EventPageModals";
import {
  type EventModalType,
  MobileStickyBar,
  RegistrationCard,
  useRegistrationCountdown,
} from "@/islands/EventPage/RegistrationCard";
import type { EventPageProps } from "@/types/eventPage";
import { useEffect, useRef, useState } from "react";
import "./EventPage.scss";

function ClockIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <polyline points="12 7 12 12 15.5 14" />
    </svg>
  );
}

function formatFrTime(timeStr: string): string {
  const [hStr, mStr] = timeStr.split(":");
  const h = Number.parseInt(hStr ?? "0", 10);
  const m = Number.parseInt(mStr ?? "0", 10);
  if (Number.isNaN(h) || Number.isNaN(m)) {
    return timeStr;
  }
  return m === 0 ? `${h}h` : `${h}h${String(m).padStart(2, "0")}`;
}

function parseLocalDate(isoDate: string): Date {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

function formatShortFrDate(isoDate: string, includeYear: boolean): string {
  const date = parseLocalDate(isoDate);
  const weekday = new Intl.DateTimeFormat("fr-FR", { weekday: "short" }).format(date);
  const day = date.getDate() === 1 ? "1er" : String(date.getDate());
  const month = new Intl.DateTimeFormat("fr-FR", { month: "short" }).format(date);
  const capWeekday = weekday.charAt(0).toUpperCase() + weekday.slice(1);
  return includeYear
    ? `${capWeekday} ${day} ${month} ${date.getFullYear()}`
    : `${capWeekday} ${day} ${month}`;
}

function getSingleDayTimeLabel(props: EventPageProps): string | null {
  if (props.startTimeStr === "00:00" && props.endTimeStr === "00:00") {
    return null;
  }
  if (props.startTimeStr === props.endTimeStr) {
    return formatFrTime(props.startTimeStr);
  }
  return `${formatFrTime(props.startTimeStr)} – ${formatFrTime(props.endTimeStr)}`;
}

function DateTimeMetaLine({ props }: { props: EventPageProps }) {
  const isSameDay = props.startIsoDate === props.endIsoDate;
  const allDay = props.startTimeStr === "00:00" && props.endTimeStr === "00:00";

  if (isSameDay) {
    const timeLabel = getSingleDayTimeLabel(props);
    const dateLabel = props.startDateLabel.charAt(0).toUpperCase() + props.startDateLabel.slice(1);
    return (
      <div className="collective-meta-line">
        <span className="collective-meta-item">
          <AddToCalendarMenu props={props} />
          <span>{dateLabel}</span>
        </span>
        {timeLabel && (
          <span className="collective-meta-item collective-meta-item--time">
            <ClockIcon />
            <span>{timeLabel}</span>
          </span>
        )}
      </div>
    );
  }

  const startYear = props.startIsoDate.slice(0, 4);
  const endYear = props.endIsoDate.slice(0, 4);
  const startLabel = formatShortFrDate(props.startIsoDate, startYear !== endYear);
  const endLabel = formatShortFrDate(props.endIsoDate, true);

  return (
    <div className="collective-meta-line">
      <span className="collective-meta-item">
        <AddToCalendarMenu props={props} />
        <span>
          {allDay
            ? `Du ${startLabel.toLowerCase()} au ${endLabel.toLowerCase()}`
            : `Du ${startLabel.toLowerCase()} (${formatFrTime(props.startTimeStr)}) au ${endLabel.toLowerCase()} (${formatFrTime(props.endTimeStr)})`}
        </span>
      </span>
    </div>
  );
}

export default function EventPageIsland(serverProps: EventPageProps) {
  // Children see the seconds left in `countdownSeconds`; at zero the card
  // switches to the state computed by the server for the opening time, so
  // the page needs no reload and the registration modal has its data.
  const countdownSeconds = useRegistrationCountdown(serverProps.countdownSeconds);
  const stateAtOpening = countdownSeconds === 0 ? serverProps.cardStateAtOpening : null;
  const props: EventPageProps = {
    ...serverProps,
    countdownSeconds: stateAtOpening ? null : countdownSeconds,
    cardState: stateAtOpening ?? serverProps.cardState,
  };
  const [openModal, setOpenModal] = useState<EventModalType>(null);
  const [descOverflow, setDescOverflow] = useState(false);
  const [descExpanded, setDescExpanded] = useState(false);
  const descRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = descRef.current;
    if (!el) {
      return;
    }
    const maxHeightPx = Number.parseFloat(getComputedStyle(el).maxHeight);
    const hasClamp = Number.isFinite(maxHeightPx) && maxHeightPx > 0;
    if (hasClamp && el.scrollHeight > maxHeightPx + 24) {
      setDescOverflow(true);
    }
  }, []);

  const activityLabel =
    props.activityNames.length > 0 ? props.activityNames.join(", ") : props.eventTypeName;
  const placesLabel = `${props.numSlots} participant${props.numSlots > 1 ? "s" : ""}`;

  return (
    <div className="collective-page" id="eventdetail">
      <div className="collective-container collective-display">
        <a className="collective-back" href={props.backUrl}>
          <img src={props.icons.back} alt="" />
          Toutes les collectives
        </a>

        <div className="collective-grid">
          <article className="collective-card">
            {props.photoUrl && (
              <div className="collective-cover">
                <img className="collective-cover-img" src={props.photoUrl} alt={props.title} />
                <div className="collective-cover-icons">
                  <img
                    src={props.eventTypeIcon.src}
                    title={props.eventTypeIcon.title}
                    alt={props.eventTypeIcon.title}
                  />
                  {props.activityIcons.map((icon) => (
                    <img key={icon.src} src={icon.src} title={icon.title} alt={icon.title} />
                  ))}
                </div>
              </div>
            )}

            <div
              className={`collective-body${props.photoUrl ? " collective-body--with-cover" : ""}`}
            >
              <header className="collective-display--header">
                <div className="collective-display--header-main">
                  <h1 className="collective-title">
                    <span>{props.title}</span>
                    {props.visibilityBadge && (
                      <span
                        className={`collective-badge collective-badge--${props.visibilityBadge.variant}`}
                      >
                        {props.visibilityBadge.label}
                      </span>
                    )}
                    {props.statusBadge && (
                      <span
                        className={`collective-badge collective-badge--${props.statusBadge.variant}`}
                      >
                        {props.statusBadge.label}
                      </span>
                    )}
                  </h1>

                  <DateTimeMetaLine props={props} />

                  {props.tags.length > 0 && (
                    <div className="collective-display--tags">
                      {props.tags.map((tag) => (
                        <span key={tag.title} className="collective-badge collective-badge--tag">
                          <img src={tag.src} title={tag.title} alt="" />
                          {tag.title}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                {!props.photoUrl && (
                  <div className="collective-display--activity-type">
                    <img
                      src={props.eventTypeIcon.src}
                      title={props.eventTypeIcon.title}
                      alt={props.eventTypeIcon.title}
                    />
                    {props.activityIcons.map((icon) => (
                      <img key={icon.src} src={icon.src} title={icon.title} alt={icon.title} />
                    ))}
                  </div>
                )}
              </header>

              <div className="collective-facts">
                <div>
                  <div className="collective-eyebrow">Activité</div>
                  <div className="collective-facts--value">{activityLabel}</div>
                </div>
                <div>
                  <div className="collective-eyebrow">Durée</div>
                  <div className="collective-facts--value">{props.durationLabel}</div>
                </div>
                <div>
                  <div className="collective-eyebrow">Places</div>
                  <div className="collective-facts--value">{placesLabel}</div>
                </div>
                <div>
                  {props.minPriceLabel ? (
                    <>
                      <div className="collective-eyebrow">Tarif</div>
                      <div className="collective-facts--value">{props.minPriceLabel}</div>
                    </>
                  ) : props.registrationCloseDateShort ? (
                    <>
                      <div className="collective-eyebrow">Clôture</div>
                      <div className="collective-facts--value">
                        {props.registrationCloseDateShort}
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="collective-eyebrow">Type</div>
                      <div className="collective-facts--value">{props.eventTypeName}</div>
                    </>
                  )}
                </div>
              </div>

              {(props.leaders.length > 0 || props.coleaders.length > 0) && (
                <section id="encadrement">
                  <h2 className="collective-section-title">Encadrement</h2>
                  <div className="collective-leaders">
                    {[...props.leaders, ...props.coleaders].map((person) => (
                      <div className="collective-person" key={`${person.role}-${person.id}`}>
                        <img className="collective-person--avatar" src={person.avatarUrl} alt="" />
                        <div className="collective-person--body">
                          {person.profileUrl ? (
                            <a className="collective-person--name" href={person.profileUrl}>
                              {person.name}
                            </a>
                          ) : (
                            <div className="collective-person--name">{person.name}</div>
                          )}
                          <div className="collective-person--role">{person.role}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <section id="description" className="collective-display--description">
                <h2 className="collective-section-title">Description</h2>
                <div
                  ref={descRef}
                  id="description-content"
                  className={`collective-description-content${
                    descOverflow && !descExpanded ? " is-clamped" : ""
                  }${descExpanded ? " is-expanded" : ""}`}
                  // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-sanitized markdown HTML from Event.rendered_description
                  dangerouslySetInnerHTML={{ __html: props.renderedDescription }}
                />
                {descOverflow && (
                  <button
                    type="button"
                    id="description-toggle"
                    className="collective-description-toggle"
                    aria-expanded={descExpanded}
                    onClick={() => setDescExpanded((v) => !v)}
                  >
                    <span>{descExpanded ? "Réduire" : "Lire la suite"}</span>
                    <img src={props.icons.arrowDown} alt="" />
                  </button>
                )}
              </section>

              {props.retexHtml && (
                <div
                  // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-rendered retex/partials/display.html
                  dangerouslySetInnerHTML={{ __html: props.retexHtml }}
                />
              )}

              {props.prices.length > 0 && (
                <section id="prices">
                  <h2 className="collective-section-title">Tarifs</h2>
                  <div id="payment_item_table" className="collective-prices">
                    {props.prices.map((row) => (
                      <div
                        className="collective-prices--row"
                        key={`${row.itemTitle}-${row.priceTitle}-${row.amountFormatted}`}
                      >
                        <div className="collective-prices--label">
                          <span>
                            {row.itemTitle} — {row.priceTitle}
                          </span>
                          {(row.meta.length > 0 || row.userGroupTextHtml) && (
                            <span className="collective-prices--meta">
                              {row.meta.map((m) => ` · ${m}`).join("")}
                              {row.userGroupTextHtml && (
                                <>
                                  {" · réservé aux "}
                                  <span
                                    // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-rendered partials/user-group-text.html
                                    dangerouslySetInnerHTML={{ __html: row.userGroupTextHtml }}
                                  />
                                </>
                              )}
                            </span>
                          )}
                        </div>
                        <div className="collective-prices--amount">{row.amountFormatted}</div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {props.files.length > 0 && (
                <section id="uploaded_files">
                  <h2 className="collective-section-title">Documents</h2>
                  <div className="collective-files">
                    {props.files.map((file) => (
                      <a
                        key={file.url}
                        className="collective-display--uploaded-file-link"
                        href={file.url}
                      >
                        <img src={props.icons.document} alt="" />
                        {file.name} <span>({file.sizeFormatted})</span>
                      </a>
                    ))}
                  </div>
                </section>
              )}

              {props.userAnswers.length > 0 && (
                <section>
                  <h2 className="collective-section-title">Vos réponses au questionnaire</h2>
                  <p>
                    Pour rappel, vous avez fourni les réponses suivantes. Pour les modifier,
                    contactez l'encadrant.
                  </p>
                  <div className="collective-answers">
                    {props.userAnswers.map((qa) => (
                      <div className="collective-answers--item" key={qa.questionTitle}>
                        <div className="collective-answers--q">{qa.questionTitle}</div>
                        <div className="collective-answers--a">{qa.value}</div>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </div>
          </article>

          <aside className="collective-sidebar">
            <RegistrationCard props={props} onOpenModal={setOpenModal} />
          </aside>
        </div>
      </div>

      <MobileStickyBar props={props} onOpenModal={setOpenModal} />

      {openModal === "register" && (
        <SelfRegisterModal props={props} waitingList={false} onClose={() => setOpenModal(null)} />
      )}
      {openModal === "register_waiting" && (
        <SelfRegisterModal props={props} waitingList={true} onClose={() => setOpenModal(null)} />
      )}
      {openModal === "unregister" && (
        <SelfUnregisterModal props={props} onClose={() => setOpenModal(null)} />
      )}
      {openModal === "participants" && (
        <ParticipantsModal props={props} onClose={() => setOpenModal(null)} />
      )}
    </div>
  );
}
