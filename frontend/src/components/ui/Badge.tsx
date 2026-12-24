import "./ui.scss";
import { classNames } from "primereact/utils";
import type { ReactNode } from "react";
import { Icon, type IconSource } from "./Icon";

export type BadgeVariant = "info" | "success" | "warning" | "danger" | "neutral" | "overlay";

interface BadgeProps {
  /** Tone of the badge; overlay is dark and translucent, for text on a photo. */
  variant?: BadgeVariant;
  /** Small icon shown before the label. */
  icon?: IconSource;
  className?: string;
  children: ReactNode;
}

/** A state or a tag. Not clickable. */
export function Badge({ variant = "info", icon, className, children }: BadgeProps) {
  return (
    <span className={classNames("ui-badge", `ui-badge--${variant}`, className)}>
      <Icon source={icon} className="ui-badge__icon" />
      {children}
    </span>
  );
}
