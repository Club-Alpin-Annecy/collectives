import "./ui.scss";
import { OverlayPanel } from "primereact/overlaypanel";
import { type KeyboardEvent, type SyntheticEvent, useRef, useState } from "react";
import { Button } from "./Button";
import { Chip } from "./Chip";
import { ControlBox } from "./ControlBox";
import { useFieldControl } from "./Field";
import { useOverlayParent } from "./Sheet";

export interface MultiSelectOption {
  id: string;
  name: string;
  /** URL of the logo. */
  icon?: string;
}

export interface MultiSelectGroup {
  label: string;
  items: MultiSelectOption[];
}

type MultiSelectProps = {
  id?: string;
  /** Accessible name. */
  label: string;
  /** Shown when nothing is chosen. */
  placeholder: string;
  value: string[];
  onChange: (ids: string[]) => void;
  /** Above this number of choices, only their count is shown. */
  maxChips?: number;
  /** 40 px instead of 44. */
  compact?: boolean;
} & (
  | { options: MultiSelectOption[]; groups?: undefined }
  | { groups: MultiSelectGroup[]; options?: undefined }
);

interface OptionProps {
  option: MultiSelectOption;
  checked: boolean;
  onToggle: () => void;
}

function Option({ option, checked, onToggle }: OptionProps) {
  return (
    <label className="ui-multiselect__option">
      <input type="checkbox" checked={checked} onChange={onToggle} />
      {option.icon && <img src={option.icon} alt="" />}
      {option.name}
    </label>
  );
}

/** Several choices in a list, with optional logos and groups. */
export function MultiSelect({
  id,
  label,
  placeholder,
  options,
  groups,
  value,
  onChange,
  maxChips = 3,
  compact,
}: MultiSelectProps) {
  const control = useFieldControl({ id });
  const { appendTo, slot } = useOverlayParent();
  const boxRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<OverlayPanel>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [width, setWidth] = useState<number>();

  const allOptions = groups ? groups.flatMap((group) => group.items) : options;
  const selected = allOptions.filter((option) => value.includes(option.id));

  // Keeps the order of the list, whatever the order of the clicks
  const select = (ids: Set<string>) =>
    onChange(allOptions.filter((option) => ids.has(option.id)).map((option) => option.id));

  const toggle = (ids: string[], checked: boolean) => {
    const next = new Set(value);
    for (const optionId of ids) {
      if (checked) {
        next.add(optionId);
      } else {
        next.delete(optionId);
      }
    }
    select(next);
  };

  const removeChip = (optionId: string) => {
    toggle([optionId], false);
    if (selected.length === 1) {
      triggerRef.current?.focus();
    }
  };

  const togglePanel = (event: SyntheticEvent) => {
    setWidth(boxRef.current?.offsetWidth);
    panelRef.current?.toggle(event, boxRef.current);
  };

  const closeOnEscape = (event: KeyboardEvent) => {
    if (!open || event.key !== "Escape") {
      return;
    }
    // Closes the panel, not the Sheet around it
    event.preventDefault();
    panelRef.current?.hide();
    triggerRef.current?.focus();
  };

  const renderOptions = (items: MultiSelectOption[]) =>
    items.map((option) => {
      const checked = value.includes(option.id);
      return (
        <Option
          key={option.id}
          option={option}
          checked={checked}
          onToggle={() => toggle([option.id], !checked)}
        />
      );
    });

  const renderGroup = (group: MultiSelectGroup) => {
    const ids = group.items.map((item) => item.id);
    const count = ids.filter((itemId) => value.includes(itemId)).length;
    const all = count === ids.length;
    return (
      <fieldset key={group.label} className="ui-multiselect__group" aria-label={group.label}>
        <label className="ui-multiselect__option ui-multiselect__option--group">
          <input
            type="checkbox"
            checked={all}
            ref={(input) => {
              if (input) {
                input.indeterminate = count > 0 && !all;
              }
            }}
            onChange={() => toggle(ids, !all)}
          />
          {group.label}
        </label>
        {renderOptions(group.items)}
      </fieldset>
    );
  };

  const names = selected.map((option) => option.name).join(", ");

  return (
    <div className="ui-multiselect" onKeyDown={closeOnEscape}>
      <ControlBox boxRef={boxRef} compact={compact}>
        {/* Covers the whole box, under the remove buttons of the chips */}
        <button
          type="button"
          ref={triggerRef}
          id={control.id}
          className="ui-multiselect__trigger"
          aria-haspopup="true"
          aria-expanded={open}
          aria-label={`${label} : ${names || placeholder}`}
          aria-describedby={control["aria-describedby"]}
          onClick={togglePanel}
        />
        <span className="ui-multiselect__values">
          {selected.length === 0 && (
            <span className="ui-multiselect__placeholder">{placeholder}</span>
          )}
          {selected.length > maxChips && <span>{selected.length} sélectionnés</span>}
          {selected.length <= maxChips &&
            selected.map((option) => (
              <Chip key={option.id} icon={option.icon} onRemove={() => removeChip(option.id)}>
                {option.name}
              </Chip>
            ))}
        </span>
        <span className="pi pi-chevron-down ui-control__chevron" aria-hidden="true" />
      </ControlBox>
      {slot}

      <OverlayPanel
        ref={panelRef}
        appendTo={appendTo}
        className="ui-panel ui-multiselect__panel"
        style={{ minWidth: width }}
        onShow={() => {
          setOpen(true);
          listRef.current?.querySelector("input")?.focus();
        }}
        onHide={() => setOpen(false)}
      >
        <div
          ref={listRef}
          className={groups ? "ui-multiselect__groups" : "ui-multiselect__options"}
        >
          {groups ? groups.map(renderGroup) : renderOptions(options)}
        </div>
        {selected.length > 0 && (
          <div className="ui-multiselect__footer">
            <Button
              variant="text"
              compact
              icon={<i className="pi pi-times" />}
              onClick={() => {
                onChange([]);
                listRef.current?.querySelector("input")?.focus();
              }}
            >
              Effacer
            </Button>
          </div>
        )}
      </OverlayPanel>
    </div>
  );
}
