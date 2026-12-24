import "./ui.scss";
import { classNames } from "primereact/utils";
import type { ButtonHTMLAttributes } from "react";

interface IconButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "aria-label" | "type"> {
  /** PrimeIcons class, e.g. "pi pi-times". */
  icon: string;
  /** Accessible name. */
  label: string;
  /** 40 px instead of 44. */
  compact?: boolean;
}

/** Action reduced to an icon. */
export function IconButton({ icon, label, compact, className, ...rest }: IconButtonProps) {
  return (
    <button
      type="button"
      className={classNames("ui-icon-button", { "ui-icon-button--compact": compact }, className)}
      aria-label={label}
      {...rest}
    >
      <span className={icon} aria-hidden="true" />
    </button>
  );
}
