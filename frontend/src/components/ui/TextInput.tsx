import { type InputHTMLAttributes, type TextareaHTMLAttributes, useRef, useState } from "react";
import { ControlBox } from "./ControlBox";
import { useFieldControl } from "./Field";
import type { IconSource } from "./Icon";

type NativeInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "value" | "onChange" | "aria-invalid"
>;

export interface TextInputProps extends NativeInputProps {
  value?: string;
  onChange?: (value: string) => void;
  icon?: IconSource;
  /** Adds a cross that empties the field; needs `value` and `onChange`. */
  clearable?: boolean;
  /** 40 px instead of 44. */
  compact?: boolean;
}

/** One line of text. */
export function TextInput({
  value,
  onChange,
  icon,
  clearable,
  compact,
  disabled,
  className,
  ...rest
}: TextInputProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const control = useFieldControl(rest);

  const clear = () => {
    onChange?.("");
    inputRef.current?.focus();
  };

  return (
    <ControlBox
      icon={icon}
      compact={compact}
      disabled={disabled}
      invalid={control["aria-invalid"]}
      className={className}
    >
      <input
        type="text"
        {...rest}
        {...control}
        ref={inputRef}
        className="ui-control__input"
        disabled={disabled}
        value={value}
        onChange={(event) => onChange?.(event.target.value)}
      />
      {clearable && value && (
        <button type="button" className="ui-control__button" aria-label="Effacer" onClick={clear}>
          <span className="pi pi-times" aria-hidden="true" />
        </button>
      )}
    </ControlBox>
  );
}

type PasswordInputProps = Omit<TextInputProps, "type" | "icon" | "clearable">;

/** Password that can be shown while typing. */
export function PasswordInput({
  value,
  onChange,
  compact,
  disabled,
  className,
  ...rest
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  const control = useFieldControl(rest);

  return (
    <ControlBox
      compact={compact}
      disabled={disabled}
      invalid={control["aria-invalid"]}
      className={className}
    >
      <input
        {...rest}
        {...control}
        type={visible ? "text" : "password"}
        className="ui-control__input"
        disabled={disabled}
        value={value}
        onChange={(event) => onChange?.(event.target.value)}
      />
      <button
        type="button"
        className="ui-control__button"
        aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
        aria-pressed={visible}
        disabled={disabled}
        onClick={() => setVisible(!visible)}
      >
        <span className={visible ? "pi pi-eye-slash" : "pi pi-eye"} aria-hidden="true" />
      </button>
    </ControlBox>
  );
}

/** Several lines of text. */
export function Textarea({
  disabled,
  className,
  rows = 3,
  ...rest
}: Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "aria-invalid">) {
  const control = useFieldControl(rest);
  return (
    <ControlBox disabled={disabled} invalid={control["aria-invalid"]} className={className}>
      <textarea
        {...rest}
        {...control}
        className="ui-control__input ui-control__input--multiline"
        disabled={disabled}
        rows={rows}
      />
    </ControlBox>
  );
}
