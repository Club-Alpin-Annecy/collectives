import "./ui.scss";
import { classNames } from "primereact/utils";
import type { ReactNode } from "react";
import { Icon, type IconSource } from "./Icon";

export type NoticeVariant = "info" | "success" | "warning" | "danger";

interface NoticeProps {
  variant?: NoticeVariant;
  /** Icon shown at the start of the notice. */
  icon?: IconSource;
  /** Announce the notice to screen readers: "status" (polite) or "alert" (assertive). */
  live?: "status" | "alert";
  className?: string;
  children: ReactNode;
}

/** Message block with an accent on its left edge. */
export function Notice({ variant = "info", icon, live, className, children }: NoticeProps) {
  return (
    <div className={classNames("ui-notice", `ui-notice--${variant}`, className)} role={live}>
      <Icon source={icon} className="ui-notice__icon" />
      <div className="ui-notice__body">{children}</div>
    </div>
  );
}
