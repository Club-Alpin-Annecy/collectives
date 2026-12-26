import "./ui.scss";
import { classNames } from "primereact/utils";
import type { InputHTMLAttributes, ReactNode } from "react";
import { FieldMessages, type FieldMessagesProps, describeControl } from "./Field";

type NativeCheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, "id" | "type" | "onChange">;

interface CheckboxProps extends NativeCheckboxProps, FieldMessagesProps {
  /** Needed with `help` or `error`, to link them to the box. */
  id?: string;
  /** May hold a link. */
  label: ReactNode;
  onChange?: (checked: boolean) => void;
}

/** An agreement or an option, sent with the form. */
export function Checkbox({
  id = "",
  label,
  help,
  error,
  onChange,
  className,
  ...rest
}: CheckboxProps) {
  return (
    <div className={classNames("ui-checkbox", className)}>
      <label className="ui-checkbox__label">
        <input
          value="y"
          {...rest}
          {...describeControl(id, { help, error })}
          id={id || undefined}
          type="checkbox"
          onChange={(event) => onChange?.(event.target.checked)}
        />
        <span>{label}</span>
      </label>
      <FieldMessages id={id} help={help} error={error} />
    </div>
  );
}
