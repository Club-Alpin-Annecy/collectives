import "./ui.scss";
import { classNames } from "primereact/utils";
import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";
import { Icon, type IconSource } from "./Icon";

/**
 * primary: main action; secondary: alternative; danger: outlined risky action;
 * destructive: filled confirmation of an irreversible action; text: minor action.
 */
export type ButtonVariant = "primary" | "secondary" | "danger" | "destructive" | "text";

interface ButtonStyleProps {
  /** Visual weight: primary is the main action of a screen. */
  variant?: ButtonVariant;
  /** Compact buttons (40 px) are for dense areas; default is 44 px. */
  compact?: boolean;
  /** Fill the width of the container. */
  block?: boolean;
  /** Small icon shown before the label. */
  icon?: IconSource;
  children: ReactNode;
}

type StyleOptions = Pick<ButtonStyleProps, "variant" | "compact" | "block"> & {
  className?: string;
};

function buttonClassName({ variant = "primary", compact, block, className }: StyleOptions) {
  return classNames(
    "ui-button",
    `ui-button--${variant}`,
    { "ui-button--compact": compact, "ui-button--block": block },
    className,
  );
}

type ButtonProps = ButtonStyleProps & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children">;

/** Squared button. `type` defaults to "button" so it never submits a form by accident. */
export function Button({
  variant,
  compact,
  block,
  icon,
  className,
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={buttonClassName({ variant, compact, block, className })}
      {...rest}
    >
      <Icon source={icon} className="ui-button__icon" />
      {children}
    </button>
  );
}

type ButtonLinkProps = ButtonStyleProps &
  Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "children"> & { href: string };

/** A link that looks like a button. */
export function ButtonLink({
  variant,
  compact,
  block,
  icon,
  className,
  children,
  ...rest
}: ButtonLinkProps) {
  return (
    <a className={buttonClassName({ variant, compact, block, className })} {...rest}>
      <Icon source={icon} className="ui-button__icon" />
      {children}
    </a>
  );
}
