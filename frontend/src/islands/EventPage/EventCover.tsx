import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import type { EventPageProps } from "@/types/eventPage";
import { Tooltip } from "primereact/tooltip";
import { type RefObject, useEffect, useRef, useState } from "react";

/** Past this many cover heights the title is out of sight and stops moving. */
const MAX_TITLE_TRAVEL = 1.5;

/** Logos beside the title on phones without a photo; the others are only read. */
const MAX_PHONE_LOGOS = 3;

/** Screens that load the lighter photo: the phone breakpoint of the stylesheet. */
const PHONE_PHOTO_MEDIA = "(max-width: 700px)";

/** Screens so wide that the usual file would be enlarged more than allowed. */
const WIDE_PHOTO_MEDIA = "(min-width: 2209px)";

/** Takes the logos that are not shown out of the keyboard's way. */
function useShownLogosOnly(row: RefObject<HTMLDivElement>) {
  useEffect(() => {
    const element = row.current;
    if (!window.ResizeObserver || !element) {
      return;
    }
    const observer = new ResizeObserver(() => {
      const logos = element.querySelectorAll("img");
      for (const logo of logos) {
        // Shown: full size and on the first line
        const shown = logo.offsetWidth > 1 && logo.offsetTop === logos[0]?.offsetTop;
        logo.tabIndex = shown ? 0 : -1;
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [row]);
}

/** The event type then the activities, named by a tooltip on hover and focus. */
function ActivityIcons({ props }: { props: EventPageProps }) {
  // PrimeReact's Tooltip listens to a target only when it changes after mounting
  const [target, setTarget] = useState<string>();
  useEffect(() => setTarget(".collective-logo"), []);
  const row = useRef<HTMLDivElement>(null);
  useShownLogosOnly(row);

  return (
    <div ref={row} className="collective-cover-icons">
      {[props.eventTypeIcon, ...props.activityIcons].map((icon, index) => (
        <img
          key={icon.src}
          className={`collective-logo${index < MAX_PHONE_LOGOS ? "" : " collective-logo--extra"}`}
          src={icon.src}
          alt={icon.title}
          data-pr-tooltip={icon.title}
          // biome-ignore lint/a11y/noNoninteractiveTabindex: the keyboard shows the tooltip too
          tabIndex={0}
        />
      ))}
      <Tooltip target={target} position="top" event="both" />
    </div>
  );
}

export function EventTags({
  props,
  className,
  variant,
}: {
  props: EventPageProps;
  className: string;
  variant: BadgeVariant;
}) {
  if (props.tags.length === 0) {
    return null;
  }
  return (
    <div className={className}>
      {props.tags.map((tag) => (
        <Badge key={tag.title} variant={variant} icon={tag.src}>
          {tag.title}
        </Badge>
      ))}
    </div>
  );
}

/**
 * Exposes the scroll position to the stylesheet: `--p`, the share of the cover
 * scrolled past (0 to 1), and `--sy`, the distance the title has to move up.
 */
function useCoverScroll(ref: RefObject<HTMLDivElement>) {
  useEffect(() => {
    const cover = ref.current;
    if (!cover || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    let frame: number | null = null;
    const update = () => {
      frame = null;
      const height = cover.offsetHeight || 1;
      const scrolled = Math.max(0, window.scrollY);
      cover.style.setProperty("--p", Math.min(1, scrolled / height).toFixed(3));
      cover.style.setProperty("--sy", Math.min(scrolled, height * MAX_TITLE_TRAVEL).toFixed(0));
    };
    const onScroll = () => {
      frame ??= requestAnimationFrame(update);
    };
    // The browser may restore a scrolled position before the island is mounted
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (frame !== null) {
        cancelAnimationFrame(frame);
      }
    };
  }, [ref]);
}

/** Logos, title and tags: on the cover, or in the card. */
export function EventHeading({ props, onCover }: { props: EventPageProps; onCover: boolean }) {
  return (
    <>
      <ActivityIcons props={props} />
      <h1 className="collective-title">
        <span>{props.title}</span>
        {props.visibilityBadge && (
          <Badge variant={props.visibilityBadge.variant}>{props.visibilityBadge.label}</Badge>
        )}
        {props.statusBadge && (
          <Badge variant={props.statusBadge.variant}>{props.statusBadge.label}</Badge>
        )}
      </h1>
      {/* Without a photo, phones show them above the date instead */}
      <EventTags
        props={props}
        className="collective-cover-tags"
        variant={onCover ? "overlay" : "info"}
      />
    </>
  );
}

/** Top of the event page: the photo, or a colour band. The heading may be moved in. */
export function EventCover({
  props,
  coverRef,
  onCover,
}: {
  props: EventPageProps;
  coverRef: RefObject<HTMLDivElement>;
  onCover: boolean;
}) {
  useCoverScroll(coverRef);
  const classes = ["collective-cover", `collective-cover--${props.photoUrl ? "photo" : "plain"}`];
  if (props.photoUrl && onCover) {
    classes.push("collective-cover--titled");
  }
  if (props.photoUrl && !(props.photoWidth && props.photoHeight)) {
    classes.push("collective-cover--unsized");
  }

  return (
    <div ref={coverRef} className={classes.join(" ")}>
      {props.photoUrl && (
        <picture>
          {props.photoPhoneUrl && <source media={PHONE_PHOTO_MEDIA} srcSet={props.photoPhoneUrl} />}
          {props.photoWideUrl && <source media={WIDE_PHOTO_MEDIA} srcSet={props.photoWideUrl} />}
          <img className="collective-cover-img" src={props.photoUrl} alt="" />
        </picture>
      )}
    </div>
  );
}
