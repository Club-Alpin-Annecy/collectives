import "./ui.scss";
import type { ReactNode } from "react";

interface SwitchProps {
  id?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  /** Label, which does not change with the state. */
  children: ReactNode;
}

/** A setting that applies at once. */
export function Switch({ id, checked, onChange, disabled, children }: SwitchProps) {
  return (
    <button
      type="button"
      id={id}
      role="switch"
      aria-checked={checked}
      className="ui-switch"
      disabled={disabled}
      onClick={() => onChange(!checked)}
    >
      <span className="ui-switch__track" aria-hidden="true" />
      {children}
    </button>
  );
}
