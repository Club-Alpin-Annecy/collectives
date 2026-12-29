import { type RefObject, useLayoutEffect, useState } from "react";
import { flushSync } from "react-dom";

/** How much the cover photo may be enlarged, compared to its original size. */
const MAX_PHOTO_ENLARGEMENT = 1.15;

/** How much over its maximum height a photo may go to cover the width. */
const HEIGHT_TOLERANCE = 1.02;

/** Space the heading needs around it to be on the photo. */
const HEADING_CLEARANCE = 20;

/**
 * For a cover of this width: its largest width/height ratio, and the margin
 * above and below a photo which does not cover the width.
 */
function coverShape(width: number) {
  if (width <= 700) {
    return { ratio: 1, margin: 16 };
  }
  if (width <= 820) {
    return { ratio: 1.5, margin: 16 };
  }
  return { ratio: 2.5, margin: 24 };
}

/**
 * Sizes the cover so that its photo is whole, and moves the heading on the photo
 * or in the card. The photo carries it when it covers the width and is high enough.
 *
 * @param heading Element holding the heading, moved between the two places so that
 *   there is only one, and that it can be measured as laid out on the cover.
 * @returns Whether the heading is on the cover.
 */
export function useCoverLayout({
  cover,
  cardHeader,
  heading,
  hasPhoto,
  photoWidth,
  photoHeight,
}: {
  cover: RefObject<HTMLDivElement>;
  cardHeader: RefObject<HTMLElement>;
  heading: HTMLElement;
  hasPhoto: boolean;
  photoWidth: number | null;
  photoHeight: number | null;
}) {
  const [onCover, setOnCover] = useState(true);

  // Before the first paint and without waiting for the file: nothing jumps
  useLayoutEffect(() => {
    const box = cover.current;
    const header = cardHeader.current;
    if (!box || !header) {
      return;
    }
    const moveToCover = () => {
      heading.className = "collective-cover-heading";
      if (heading.parentElement !== box) {
        box.append(heading);
      }
      return true;
    };
    const moveToCard = () => {
      heading.className = "collective-card-heading";
      if (heading.parentElement !== header) {
        header.prepend(heading);
      }
      return false;
    };
    const place = () => {
      if (!hasPhoto) {
        return moveToCover();
      }
      // Unreadable file: it keeps its own size, and cannot carry the heading
      if (!photoWidth || !photoHeight) {
        return moveToCard();
      }
      const width = box.offsetWidth;
      const { ratio, margin } = coverShape(width);
      const fullHeight = (width * photoHeight) / photoWidth;
      const maxHeight = width / ratio;
      const covers =
        width <= photoWidth * MAX_PHOTO_ENLARGEMENT && fullHeight <= maxHeight * HEIGHT_TOLERANCE;
      const height = covers
        ? fullHeight
        : Math.min(maxHeight, photoHeight * MAX_PHOTO_ENLARGEMENT + 2 * margin);
      box.style.setProperty("--cover-height", `${height}px`);
      box.style.setProperty("--photo-margin", `${covers ? 0 : margin}px`);
      if (!covers) {
        return moveToCard();
      }
      moveToCover();
      return heading.offsetHeight + HEADING_CLEARANCE <= height || moveToCard();
    };

    let mounted = true;
    setOnCover(place());
    const update = () => {
      if (mounted) {
        // No frame with the colors of the other place
        flushSync(() => setOnCover(place()));
      }
    };
    document.fonts?.ready.then(update);
    // The picture is as wide as the cover and, unlike it, keeps its height when
    // the cover is resized here, which the observer would report as a loop
    const picture = box.querySelector("picture");
    const observer = window.ResizeObserver && picture ? new ResizeObserver(update) : null;
    if (picture) {
      observer?.observe(picture);
    }
    return () => {
      mounted = false;
      observer?.disconnect();
      heading.remove();
    };
  }, [cover, cardHeader, heading, hasPhoto, photoWidth, photoHeight]);

  return onCover;
}
