import "./ui.scss";
import { classNames } from "primereact/utils";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Icon, type IconSource } from "./Icon";

interface ToggleButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "type"> {
  /** Blue tint: the area is open, or holds settings in use. */
  active?: boolean;
  /** Number of settings in use, hidden at 0. */
  count?: number;
  /** What `count` counts, read after it by screen readers. */
  countLabel?: string;
  icon?: IconSource;
  children: ReactNode;
}

/** Opens or closes an area, and shows that it holds settings in use. */
export function ToggleButton({
  active,
  count = 0,
  countLabel,
  icon,
  className,
  children,
  ...rest
}: ToggleButtonProps) {
  return (
    <button
      type="button"
      className={classNames("ui-toggle-button", { "is-active": active }, className)}
      {...rest}
    >
      <Icon source={icon} className="ui-toggle-button__icon" />
      <span>{children}</span>
      {count > 0 && (
        <span className="ui-toggle-button__count">
          {count}
          {countLabel && <span className="visually-hidden"> {countLabel}</span>}
        </span>
      )}
    </button>
  );
}
