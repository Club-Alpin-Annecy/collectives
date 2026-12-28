import { Badge } from "@/components/ui/Badge";
import { ProgressBar } from "@/components/ui/ProgressBar";
import {
  EVENT_VISIBILITY_LABELS,
  availability,
  isEventCancelled,
  isEventPending,
} from "@/islands/EventList/availability";
import { DATE_RANGE_SEPARATOR, formatEventCardDate } from "@/islands/EventList/formatEventDate";
import type { EventItem } from "@/types/event";

export interface EventListItemProps {
  eventItem: EventItem;
  now?: Date;
}

const MAX_VISIBLE_TAGS = 2;

function EventDateLabel({ label }: { label: string }) {
  const [from, to] = label.split(DATE_RANGE_SEPARATOR);
  if (to === undefined) {
    return <>{label}</>;
  }
  return (
    <>
      {from}
      <span aria-hidden="true">{DATE_RANGE_SEPARATOR}</span>
      <span className="visually-hidden"> au </span>
      {to}
    </>
  );
}

function ClockIcon() {
  return (
    <svg
      viewBox="0 0 16 16"
      width="13"
      height="13"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      aria-hidden="true"
    >
      <circle cx="8" cy="8" r="6.5" />
      <path d="M8 4.5V8l2.5 1.5" strokeLinecap="round" />
    </svg>
  );
}

export function EventListItem({ eventItem, now }: EventListItemProps) {
  const cancelled = isEventCancelled(eventItem.status);
  const pending = isEventPending(eventItem.status);
  const visibilityLabel = EVENT_VISIBILITY_LABELS[eventItem.visibility];
  const state = availability(eventItem, now);
  const dateLabel = formatEventCardDate(eventItem.start, eventItem.end);

  const hasBadges = pending || Boolean(state.badge) || Boolean(visibilityLabel);
  const firstLeader = eventItem.leaders[0];
  const extraLeadersCount = eventItem.leaders.length - 1;
  const visibleTags = eventItem.tags.slice(0, MAX_VISIBLE_TAGS);
  const extraTagsCount = eventItem.tags.length - visibleTags.length;

  const showSlots = state.barTone !== null && eventItem.num_slots > 0;
  const occupiedSlots = Math.max(0, eventItem.occupied_slots);

  return (
    <a
      className={cancelled ? "event-card event-card--cancelled" : "event-card"}
      href={eventItem.view_uri}
      data-event-id={eventItem.id}
    >
      <div className="event-card-photo">
        <img className="event-card-photo-img" src={eventItem.photo_uri} alt={eventItem.title} />

        {hasBadges && (
          <div className="event-card-badges">
            {pending && <Badge variant="neutral">À valider</Badge>}
            {state.badge && state.badgeTone && (
              <Badge variant={state.badgeTone}>{state.badge}</Badge>
            )}
            {visibilityLabel && <Badge variant="neutral">{visibilityLabel}</Badge>}
          </div>
        )}

        {eventItem.activity_types.length > 0 && (
          <div className="event-card-icons">
            {eventItem.activity_types.map((type) => (
              <img
                key={type.id || type.icon}
                src={`/static/caf/icon/${type.icon}.svg`}
                alt={type.name}
                title={type.name}
              />
            ))}
          </div>
        )}

        {dateLabel && (
          <Badge variant="overlay" icon={<ClockIcon />} className="event-card-when">
            <span>
              <EventDateLabel label={dateLabel} />
            </span>
          </Badge>
        )}
      </div>

      <div className="event-card-body">
        <div className="event-card-title">{eventItem.title}</div>

        {dateLabel && (
          <div className="event-card-time">
            <EventDateLabel label={dateLabel} />
          </div>
        )}

        {firstLeader && (
          <div className="event-card-leader">
            <img src={firstLeader.avatar_uri} alt="" />
            <span>
              {firstLeader.full_name}
              {extraLeadersCount > 0 && (
                <>
                  {" "}
                  <span className="event-card-muted">+{extraLeadersCount}</span>
                </>
              )}
            </span>
          </div>
        )}

        {visibleTags.length > 0 && (
          <div className="event-card-tags">
            {visibleTags.map((tag) => (
              <Badge key={tag.short}>{tag.name}</Badge>
            ))}
            {extraTagsCount > 0 && <Badge variant="neutral">+{extraTagsCount}</Badge>}
          </div>
        )}

        <div className="event-card-footer">
          <span className={`event-card-avail event-card-avail--${state.tone}`}>
            {state.phoneText ? (
              <>
                <span className="event-card-avail-wide">{state.text}</span>
                <span className="event-card-avail-phone">{state.phoneText}</span>
              </>
            ) : (
              state.text
            )}
          </span>
          {showSlots && (
            <div className="event-card-slots">
              <ProgressBar
                className="event-card-bar"
                value={occupiedSlots}
                max={eventItem.num_slots}
                tone={state.barTone ?? undefined}
              />
              <span className="event-card-muted">
                {occupiedSlots}/{eventItem.num_slots}
              </span>
            </div>
          )}
        </div>
      </div>
    </a>
  );
}
