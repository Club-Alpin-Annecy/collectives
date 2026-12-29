import { getEvents } from "@/api/events";
import {
  EventListFilters,
  type EventListViewMode,
  normalizeSavedActivities,
  pruneUnknownOptions,
} from "@/islands/EventList/EventListFilters";
import { EventListItem } from "@/islands/EventList/EventListItem";
import { EventListLegacyItem } from "@/islands/EventList/EventListLegacyItem";
import { EventListLegacySkeleton } from "@/islands/EventList/EventListLegacySkeleton";
import { EventListSkeleton } from "@/islands/EventList/EventListSkeleton";
import type { EventFiltersState, EventItem, EventListProps } from "@/types/event";
import { Accordion, AccordionTab } from "primereact/accordion";
import { Paginator, type PaginatorPageChangeEvent } from "primereact/paginator";
import {
  useCallback,
  useDeferredValue,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import "./EventList.scss";
import "./EventListLegacy.scss";

const FILTERS_STORAGE_KEY = "eventlist-filters";
const VIEW_MODE_STORAGE_KEY = "eventlist-view-mode";
const DEFAULT_PAGE_SIZE = 25;
const TEXT_FILTER_DEBOUNCE_MS = 300;
// Opacity of the dark layer over the cover photo once it is fully scrolled
const COVER_MAX_DIM = 0.55;

export function formatEventGroupDate(isoDate: string): string {
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) {
    return isoDate;
  }
  const weekday = new Intl.DateTimeFormat("fr-FR", { weekday: "long" }).format(date);
  const dayNum = date.getDate();
  const dayStr = dayNum === 1 ? "1er" : String(dayNum);
  const month = new Intl.DateTimeFormat("fr-FR", { month: "long" }).format(date);
  const year = date.getFullYear();
  return `${weekday} ${dayStr} ${month} ${year}`;
}

export function groupEventsByDate(events: EventItem[]): Record<string, EventItem[]> {
  return events.reduce<Record<string, EventItem[]>>((acc, event) => {
    const dateKey = formatEventGroupDate(event.start);
    if (!acc[dateKey]) {
      acc[dateKey] = [];
    }
    acc[dateKey].push(event);
    return acc;
  }, {});
}

function getStartingPageFromHash(): number {
  if (typeof window === "undefined") {
    return 1;
  }
  const match = window.location.hash.match(/#(\d+)/);
  return match?.[1] ? Number(match[1]) : 1;
}

function loadInitialFilters(props: EventListProps): EventFiltersState {
  let saved: Partial<EventFiltersState> = {};
  if (typeof window !== "undefined") {
    try {
      const raw = window.localStorage.getItem(FILTERS_STORAGE_KEY);
      if (raw) {
        saved = JSON.parse(raw) as Partial<EventFiltersState>;
      }
    } catch {
      saved = {};
    }
  }

  const rawActivities = props.initialActivity ? [props.initialActivity] : saved.activities || [];

  return {
    activities: normalizeSavedActivities(rawActivities, props.activityGroups),
    eventTypes: pruneUnknownOptions(saved.eventTypes, props.eventTypes),
    eventTags: pruneUnknownOptions(saved.eventTags, props.eventTags),
    date: null,
    title: "",
    leader: "",
    displayCancelled: Boolean(saved.displayCancelled),
  };
}

function loadInitialViewMode(): EventListViewMode {
  if (typeof window === "undefined") {
    return "cards";
  }
  try {
    return window.localStorage.getItem(VIEW_MODE_STORAGE_KEY) === "list" ? "list" : "cards";
  } catch {
    return "cards";
  }
}

/**
 * Before a day is folded from its stuck heading, scroll back to the top of that
 * day, so that the folded heading stays where it is on screen.
 */
export function keepDayHeadingInView(target: Element) {
  const heading = target.closest(".p-accordion-header");
  const day = heading?.parentElement;
  if (!heading || !day) {
    return;
  }
  const stuckTop = Number.parseFloat(window.getComputedStyle(heading).top) || 0;
  const offset = day.getBoundingClientRect().top - stuckTop;
  if (offset < 0) {
    window.scrollBy({ top: offset, behavior: "instant" });
  }
}

export default function EventListIsland(props: EventListProps) {
  const startingPage = useMemo(() => getStartingPageFromHash(), []);
  const eventListRef = useRef<HTMLDivElement>(null);
  const eventsTopRef = useRef<HTMLDivElement>(null);
  const coverRef = useRef<HTMLDivElement>(null);
  // Event to keep at the same place on screen after the next load
  const scrollAnchorRef = useRef<{ id: number; top: number; awaitingData: boolean } | null>(null);
  const [keepListWhileLoading, setKeepListWhileLoading] = useState<boolean>(false);

  const [eventParams, setEventParams] = useState({
    page: startingPage,
    pageSize: DEFAULT_PAGE_SIZE,
    first: (startingPage - 1) * DEFAULT_PAGE_SIZE,
  });

  const [eventFilters, setEventFilters] = useState<EventFiltersState>(() =>
    loadInitialFilters(props),
  );
  const [viewMode, setViewMode] = useState<EventListViewMode>(() => loadInitialViewMode());
  // Defer swapping the event grid/list DOM so the switch thumb slides without stalling
  const renderedViewMode = useDeferredValue(viewMode);
  // Filters sent to the server: text criteria are debounced, the others apply at once
  const [requestFilters, setRequestFilters] = useState<EventFiltersState>(eventFilters);
  const lastTextRef = useRef(JSON.stringify([eventFilters.title, eventFilters.leader]));
  const [loading, setLoading] = useState<boolean>(true);
  const [groupedEvents, setGroupedEvents] = useState<Record<string, EventItem[]>>({});
  const [openTabs, setOpenTabs] = useState<number[]>([]);
  const [eventCount, setEventCount] = useState<number>(0);

  // Smooth scroll to the first event, below the banner message and the filters
  const gotoFirstEvent = useCallback(() => {
    eventsTopRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, []);

  // Expose the scroll progress over the cover to CSS: motto fade and photo dimming
  useEffect(() => {
    const cover = coverRef.current;
    if (!cover || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    let frame = 0;
    const update = () => {
      frame = 0;
      const progress = Math.min(1, Math.max(0, window.scrollY / (cover.offsetHeight || 1)));
      cover.style.setProperty("--p", progress.toFixed(3));
      cover.style.setProperty("--dim", (progress * COVER_MAX_DIM).toFixed(3));
    };
    const schedule = () => {
      frame ||= window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      window.cancelAnimationFrame(frame);
    };
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    try {
      window.localStorage.setItem(FILTERS_STORAGE_KEY, JSON.stringify(eventFilters));
    } catch {
      // Ignore storage quota errors
    }
  }, [eventFilters]);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    try {
      window.localStorage.setItem(VIEW_MODE_STORAGE_KEY, viewMode);
    } catch {
      // Ignore storage quota errors
    }
  }, [viewMode]);

  // Typing a title or a leader name sends a single request once the user pauses
  useEffect(() => {
    const text = JSON.stringify([eventFilters.title, eventFilters.leader]);
    const typing = text !== lastTextRef.current;
    lastTextRef.current = text;
    if (!typing) {
      setRequestFilters(eventFilters);
      return;
    }
    const timer = window.setTimeout(() => setRequestFilters(eventFilters), TEXT_FILTER_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [eventFilters]);

  useEffect(() => {
    let active = true;
    setLoading(true);

    getEvents({ page: eventParams.page, pageSize: eventParams.pageSize }, requestFilters)
      .then((response) => {
        if (!active) {
          return;
        }
        const grouped = groupEventsByDate(response.data || []);
        if (scrollAnchorRef.current) {
          scrollAnchorRef.current.awaitingData = false;
        }
        setGroupedEvents(grouped);
        setOpenTabs(Object.keys(grouped).map((_, index) => index));
        setEventCount(response.total ?? (response.last_page || 0) * eventParams.pageSize);
      })
      .finally(() => {
        if (active) {
          setLoading(false);
          setKeepListWhileLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [requestFilters, eventParams.page, eventParams.pageSize]);

  // Put the remembered event back where it was on screen, or go to the top of the list
  useLayoutEffect(() => {
    const anchor = scrollAnchorRef.current;
    if (loading || !anchor || anchor.awaitingData) {
      return;
    }
    scrollAnchorRef.current = null;
    const element = eventListRef.current?.querySelector(`[data-event-id="${anchor.id}"]`);
    if (!element) {
      gotoFirstEvent();
      return;
    }
    const delta = element.getBoundingClientRect().top - anchor.top;
    if (delta !== 0) {
      window.scrollBy(0, delta);
    }
  }, [loading, gotoFirstEvent]);

  const handlePaginatorChange = (pageState: PaginatorPageChangeEvent) => {
    const pageNumber = pageState.page + 1;
    // The paginator is at the bottom of the list: when the page size changes, keep
    // the last event in place so that reading goes on from there
    const lastEvent = Object.values(groupedEvents).flat().at(-1);
    const lastElement = lastEvent
      ? eventListRef.current?.querySelector(`[data-event-id="${lastEvent.id}"]`)
      : null;
    if (pageState.rows !== eventParams.pageSize && lastEvent && lastElement) {
      scrollAnchorRef.current = {
        id: lastEvent.id,
        top: lastElement.getBoundingClientRect().top,
        awaitingData: true,
      };
      setKeepListWhileLoading(true);
    } else {
      scrollAnchorRef.current = null;
      setKeepListWhileLoading(false);
    }
    setEventParams({
      page: pageNumber,
      pageSize: pageState.rows,
      first: pageState.first,
    });
    if (typeof window !== "undefined") {
      window.history.pushState(null, "", `#${pageNumber}`);
    }
    if (!scrollAnchorRef.current) {
      gotoFirstEvent();
    }
  };

  const dateKeys = Object.keys(groupedEvents);

  return (
    <div className="event-list-page">
      <div ref={coverRef} id="cover" className="cover--parallax">
        <div>
          <img src={props.siteParams.coverLogo} className="motto" alt="L'esprit club alpin" />
        </div>
      </div>

      <div ref={eventListRef} id="eventlist" className="page-content">
        {props.siteParams.bannerMessage && (
          <div id="banner-message">
            <h5 className="heading-1">Message important</h5>
            <div
              // biome-ignore lint/security/noDangerouslySetInnerHtml: Server-sanitized markdown HTML from Configuration.BANNER_MESSAGE
              dangerouslySetInnerHTML={{
                __html: props.siteParams.bannerMessage,
              }}
            />
          </div>
        )}

        <div className="collectives-list">
          <EventListFilters
            filters={eventFilters}
            activityGroups={props.activityGroups}
            eventTypes={props.eventTypes}
            eventTags={props.eventTags}
            viewMode={viewMode}
            onFiltersChange={setEventFilters}
            onViewModeChange={setViewMode}
          />

          <div ref={eventsTopRef} className="collectives-list--events">
            {loading && !keepListWhileLoading ? (
              renderedViewMode === "cards" ? (
                <div className="event-card-grid">
                  {[1, 2, 3, 4, 5, 6].map((n) => (
                    <EventListSkeleton key={n} />
                  ))}
                </div>
              ) : (
                <div className="collectives-list--legacy">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <EventListLegacySkeleton key={n} />
                  ))}
                </div>
              )
            ) : (
              <Accordion
                multiple
                activeIndex={openTabs}
                onTabClose={(e) => keepDayHeadingInView(e.originalEvent.target as Element)}
                onTabChange={(e) =>
                  setOpenTabs(Array.isArray(e.index) ? e.index : e.index === null ? [] : [e.index])
                }
              >
                {dateKeys.map((date) => (
                  <AccordionTab
                    key={date}
                    header={date}
                    pt={{
                      headerAction: { className: "p-accordionheader" },
                    }}
                  >
                    {renderedViewMode === "cards" ? (
                      <div className="event-card-grid">
                        {groupedEvents[date].map((eventItem) => (
                          <EventListItem key={eventItem.id} eventItem={eventItem} />
                        ))}
                      </div>
                    ) : (
                      <div className="collectives-list--legacy">
                        {groupedEvents[date].map((eventItem) => (
                          <EventListLegacyItem
                            key={eventItem.id}
                            eventItem={eventItem}
                            eventStatusLabels={props.eventStatusLabels}
                          />
                        ))}
                      </div>
                    )}
                  </AccordionTab>
                ))}
              </Accordion>
            )}
          </div>

          <Paginator
            first={eventParams.first}
            rows={eventParams.pageSize}
            totalRecords={eventCount}
            rowsPerPageOptions={[25, 50, 100]}
            onPageChange={handlePaginatorChange}
          />
        </div>
      </div>
    </div>
  );
}
