import "./ui.scss";
import { classNames } from "primereact/utils";
import type { HTMLAttributes, Ref } from "react";
import { Icon, type IconSource } from "./Icon";

interface ControlBoxProps extends HTMLAttributes<HTMLDivElement> {
  icon?: IconSource;
  /** 40 px instead of 44. */
  compact?: boolean;
  invalid?: boolean;
  disabled?: boolean;
  boxRef?: Ref<HTMLDivElement>;
}

/**
 * Border, background and focus ring shared by all the fields. The input inside
 * has no border nor outline of its own.
 */
export function ControlBox({
  icon,
  compact,
  invalid,
  disabled,
  boxRef,
  className,
  children,
  ...rest
}: ControlBoxProps) {
  return (
    <div
      ref={boxRef}
      className={classNames(
        "ui-control",
        {
          "ui-control--compact": compact,
          "ui-control--invalid": invalid,
          "ui-control--disabled": disabled,
        },
        className,
      )}
      {...rest}
    >
      <Icon source={icon} className="ui-control__icon" />
      {children}
    </div>
  );
}
