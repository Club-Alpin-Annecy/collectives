import "./ui.scss";
import type { CSSProperties, ReactElement } from "react";

interface SegmentedControlProps<Value extends string> {
  /** Accessible name of the group. */
  label: string;
  /** On tablets and phones, only the icon of each option is shown. */
  options: { value: Value; label: string; icon: ReactElement }[];
  value: Value;
  onChange: (value: Value) => void;
}

/** Two or three exclusive views, with a thumb sliding to the chosen one. */
export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  onChange,
}: SegmentedControlProps<Value>) {
  const position = {
    "--count": options.length,
    "--index": options.findIndex((option) => option.value === value),
  } as CSSProperties;

  return (
    <fieldset className="ui-segmented" aria-label={label} style={position}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className="ui-segmented__option"
          aria-pressed={option.value === value}
          title={option.label}
          onClick={() => onChange(option.value)}
        >
          <span className="ui-segmented__icon" aria-hidden="true">
            {option.icon}
          </span>
          <span className="ui-segmented__label">{option.label}</span>
        </button>
      ))}
    </fieldset>
  );
}
