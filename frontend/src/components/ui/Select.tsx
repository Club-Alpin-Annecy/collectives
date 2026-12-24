import "./ui.scss";
import { Dropdown } from "primereact/dropdown";
import { classNames } from "primereact/utils";
import { useFieldControl } from "./Field";
import { useOverlayParent } from "./Sheet";

interface SelectProps {
  id?: string;
  /** Sent with the form, like the name of a native `<select>`. */
  name?: string;
  options: { value: string; label: string }[];
  value?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
  required?: boolean;
  disabled?: boolean;
  /** 40 px instead of 44. */
  compact?: boolean;
  /** Accessible name when there is no Field around. */
  "aria-label"?: string;
}

/** One choice in a list. */
export function Select({
  id,
  name,
  options,
  value,
  onChange,
  placeholder,
  required,
  disabled,
  compact,
  "aria-label": ariaLabel,
}: SelectProps) {
  const control = useFieldControl({ id, required });
  const { appendTo, slot } = useOverlayParent();

  return (
    <>
      <Dropdown
        inputId={control.id}
        name={disabled ? undefined : name}
        options={options}
        value={value}
        onChange={(event) => onChange?.(event.value)}
        placeholder={placeholder}
        required={control.required}
        disabled={disabled}
        invalid={control["aria-invalid"]}
        aria-describedby={control["aria-describedby"]}
        aria-label={ariaLabel}
        appendTo={appendTo}
        className={classNames("ui-control ui-select", {
          "ui-control--compact": compact,
          "ui-control--invalid": control["aria-invalid"],
          "ui-control--disabled": disabled,
        })}
        panelClassName="ui-panel ui-select__panel"
        dropdownIcon="pi pi-chevron-down"
        checkmark
        highlightOnSelect
      />
      {slot}
    </>
  );
}
