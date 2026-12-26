import "./ui.scss";
import type { InputHTMLAttributes, ReactNode } from "react";

interface ChoiceCardProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "onChange" | "className"> {
  /** Same for the whole group. */
  name: string;
  value: string;
  label: ReactNode;
  /** Shown on the right, in bold: an amount for instance. */
  aside?: ReactNode;
  onChange: (value: string) => void;
}

/** Radio button for a choice that needs an explanation or an amount. Group them in a fieldset. */
export function ChoiceCard({ label, aside, onChange, ...rest }: ChoiceCardProps) {
  return (
    <label className="ui-choice">
      <input type="radio" {...rest} onChange={(event) => onChange(event.target.value)} />
      <span className="ui-choice__label">{label}</span>
      {aside && <span className="ui-choice__aside">{aside}</span>}
    </label>
  );
}
