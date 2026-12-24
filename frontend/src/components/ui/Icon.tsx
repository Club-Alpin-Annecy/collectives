import type { ReactElement } from "react";

/** URL of an image, or an element such as `<i className="pi pi-search" />`. */
export type IconSource = string | ReactElement;

/** Decorative icon of a component; the label next to it carries the meaning. */
export function Icon({ source, className }: { source?: IconSource; className: string }) {
  if (!source) {
    return null;
  }
  if (typeof source === "string") {
    return <img className={className} src={source} alt="" />;
  }
  return (
    <span className={className} aria-hidden="true">
      {source}
    </span>
  );
}
