import type { EventPageProps } from "@/types/eventPage";
import { useEffect, useRef, useState } from "react";

function formatCompactDate(isoDate: string, timeStr: string): string {
  return `${isoDate.replaceAll("-", "")}T${timeStr.replace(":", "")}00`;
}

function escapeIcsText(value: string): string {
  return value
    .replaceAll("\\", "\\\\")
    .replaceAll(";", "\\;")
    .replaceAll(",", "\\,")
    .replace(/\r?\n/g, "\\n");
}

function nextDayIso(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y ?? 1970, (m ?? 1) - 1, (d ?? 1) + 1));
  return dt.toISOString().slice(0, 10);
}

function isAllDayEvent(props: EventPageProps): boolean {
  return props.startTimeStr === "00:00" && props.endTimeStr === "00:00";
}

export function buildGoogleCalendarUrl(props: EventPageProps): string {
  const dates = isAllDayEvent(props)
    ? `${props.startIsoDate.replaceAll("-", "")}/${nextDayIso(props.endIsoDate).replaceAll("-", "")}`
    : `${formatCompactDate(props.startIsoDate, props.startTimeStr)}/${formatCompactDate(props.endIsoDate, props.endTimeStr)}`;

  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: props.title,
    details: props.descriptionRaw,
    dates,
    ctz: "Europe/Paris",
  });
  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}

export function buildIcsContent(props: EventPageProps): string {
  const allDay = isAllDayEvent(props);
  const dtStart = allDay
    ? `DTSTART;VALUE=DATE:${props.startIsoDate.replaceAll("-", "")}`
    : `DTSTART;TZID=Europe/Paris:${formatCompactDate(props.startIsoDate, props.startTimeStr)}`;
  const dtEnd = allDay
    ? `DTEND;VALUE=DATE:${nextDayIso(props.endIsoDate).replaceAll("-", "")}`
    : `DTEND;TZID=Europe/Paris:${formatCompactDate(props.endIsoDate, props.endTimeStr)}`;

  const nowStamp = new Date()
    .toISOString()
    .replace(/[-:]/g, "")
    .replace(/\.\d{3}Z$/, "Z");

  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Collectives//Event//FR",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    `UID:collectives-event-${props.id}@cafannecy.fr`,
    `DTSTAMP:${nowStamp}`,
    dtStart,
    dtEnd,
    `SUMMARY:${escapeIcsText(props.title)}`,
    `DESCRIPTION:${escapeIcsText(props.descriptionRaw)}`,
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}

function downloadIcsFile(props: EventPageProps): void {
  const content = buildIcsContent(props);
  const blob = new Blob([content], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  const slug = props.title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  link.download = `${slug || `collective-${props.id}`}.ics`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function CalendarPlusIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="3" y="4" width="18" height="18" rx="2" />
      <line x1="16" y1="2" x2="16" y2="6" />
      <line x1="8" y1="2" x2="8" y2="6" />
      <line x1="3" y1="10" x2="21" y2="10" />
      <line x1="12" y1="13" x2="12" y2="19" />
      <line x1="9" y1="16" x2="15" y2="16" />
    </svg>
  );
}

export function AddToCalendarMenu({ props }: { props: EventPageProps }) {
  const [open, setOpen] = useState(false);
  const wrapperRef = useRef<HTMLSpanElement>(null);

  const todayIso = new Date().toISOString().slice(0, 10);
  const isPast = props.endIsoDate < todayIso;

  useEffect(() => {
    if (!open) {
      return;
    }
    const handleClickOutside = (event: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  if (isPast) {
    return (
      <span className="collective-agenda--static" aria-hidden="true">
        <svg
          width="15"
          height="15"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <rect x="3" y="4" width="18" height="18" rx="2" />
          <line x1="16" y1="2" x2="16" y2="6" />
          <line x1="8" y1="2" x2="8" y2="6" />
          <line x1="3" y1="10" x2="21" y2="10" />
        </svg>
      </span>
    );
  }

  return (
    <span className="collective-agenda" ref={wrapperRef}>
      <button
        type="button"
        className="collective-agenda--icon-btn"
        aria-label="Ajouter à mon agenda"
        title="Ajouter à mon agenda"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
      >
        <CalendarPlusIcon />
      </button>

      {open && (
        <div className="collective-agenda--menu" role="menu">
          <a
            role="menuitem"
            href={buildGoogleCalendarUrl(props)}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => setOpen(false)}
          >
            Google Agenda
          </a>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              downloadIcsFile(props);
              setOpen(false);
            }}
          >
            Apple / Outlook / iCal (.ics)
          </button>
        </div>
      )}
    </span>
  );
}
