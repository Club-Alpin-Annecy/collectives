import "./datepicker.scss";
import { Calendar } from "primereact/calendar";
import { type KeyboardEvent, type MouseEvent, useEffect, useRef, useState } from "react";
import { ControlBox } from "./ControlBox";
import { useFieldControl } from "./Field";
import { useOverlayParent } from "./Sheet";

interface DatePickerProps {
  id?: string;
  /** Name of the form field sent as yyyy-mm-dd, like a native date input. */
  name?: string;
  value: Date | null;
  onChange: (date: Date | null) => void;
  placeholder?: string;
  /** First and last year of the month and year lists, for a distant date. */
  yearRange?: [number, number];
  required?: boolean;
  /** 40 px instead of 44. */
  compact?: boolean;
}

function toIsoDate(date: Date): string {
  const pad = (part: number, length: number) => String(part).padStart(length, "0");
  return [pad(date.getFullYear(), 4), pad(date.getMonth() + 1, 2), pad(date.getDate(), 2)].join(
    "-",
  );
}

/** A date, typed (jj/mm/aaaa) or picked in a calendar. */
export function DatePicker({
  id,
  name,
  value,
  onChange,
  placeholder,
  yearRange,
  required,
  compact,
}: DatePickerProps) {
  const calendarRef = useRef<Calendar>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  // What is being typed, until it is a date
  const [draft, setDraft] = useState("");
  const control = useFieldControl({ id, required });
  const { appendTo, slot } = useOverlayParent();

  useEffect(() => {
    const input = inputRef.current;
    if (!input) {
      return;
    }
    input.setCustomValidity(draft ? "Saisissez une date au format jj/mm/aaaa." : "");
    // Calendar does not forward these attributes to its input
    for (const name of ["aria-invalid", "aria-describedby"] as const) {
      if (control[name]) {
        input.setAttribute(name, String(control[name]));
      } else {
        input.removeAttribute(name);
      }
    }
  });

  // Calendar moves the focus to a day when it opens: bring it back, to type the date.
  // The down arrow then goes to the days.
  useEffect(() => {
    if (open) {
      inputRef.current?.focus();
    }
  }, [open]);

  const update = (next: Date | string | null | undefined) => {
    const isDate = next instanceof Date;
    setDraft(isDate ? "" : (next ?? ""));
    onChange(isDate ? next : null);
  };

  // The clicks in the panel bubble up to here too
  const openOnClick = (event: MouseEvent) => {
    if (event.target === inputRef.current || event.target === event.currentTarget) {
      setOpen(true);
    }
  };

  const handleKeys = (event: KeyboardEvent) => {
    if (!open) {
      return;
    }
    if (event.key === "Escape") {
      // Closes the calendar, not the Sheet around it
      event.preventDefault();
      setOpen(false);
      inputRef.current?.focus();
    }
    if (event.key === "ArrowDown" && event.target === inputRef.current) {
      event.preventDefault();
      calendarRef.current?.getOverlay()?.querySelector<HTMLElement>("td [tabindex='0']")?.focus();
    }
  };

  return (
    <>
      <ControlBox
        icon={<i className="pi pi-calendar" />}
        compact={compact}
        invalid={control["aria-invalid"]}
        className="ui-datepicker"
        onClick={openOnClick}
        onKeyDown={handleKeys}
      >
        <Calendar
          ref={calendarRef}
          inputRef={inputRef}
          inputId={control.id}
          dateFormat="dd/mm/yy"
          keepInvalid
          value={value ?? ((draft || null) as Date | null)}
          onChange={(event) => update(event.value)}
          onSelect={() => inputRef.current?.focus()}
          // The button leaves with the panel, and would take the focus with it
          onClearButtonClick={() => inputRef.current?.focus()}
          // Without a form to refuse it, an unfinished date is dropped
          onBlur={() => !name && setDraft("")}
          visible={open}
          // PrimeReact 10 says `visible: true` when it closes, except on a picked
          // day: only a closing comes with a callback
          onVisibleChange={(event) => setOpen(!event.callback)}
          showOnFocus={false}
          placeholder={placeholder ?? (yearRange ? "jj/mm/aaaa" : undefined)}
          required={control.required}
          appendTo={appendTo}
          panelClassName="ui-datepicker__panel"
          monthNavigator={Boolean(yearRange)}
          yearNavigator={Boolean(yearRange)}
          yearRange={yearRange?.join(":")}
          showButtonBar
        />
        {name && <input type="hidden" name={name} value={value ? toIsoDate(value) : ""} />}
      </ControlBox>
      {slot}
    </>
  );
}
