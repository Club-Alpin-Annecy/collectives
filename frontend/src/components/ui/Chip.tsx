import "./ui.scss";
import { useRef } from "react";
import { Icon, type IconSource } from "./Icon";

interface ChipProps {
  icon?: IconSource;
  onRemove: () => void;
  /** Also names the remove button. */
  children: string;
}

const REMOVE_CLASS = "ui-chip__remove";

/** A chosen value that can be removed. Removing it moves the focus to a neighbour. */
export function Chip({ icon, onRemove, children }: ChipProps) {
  const chipRef = useRef<HTMLSpanElement>(null);

  const remove = () => {
    const chip = chipRef.current;
    const neighbour = [chip?.nextElementSibling, chip?.previousElementSibling]
      .map((sibling) => sibling?.querySelector<HTMLElement>(`.${REMOVE_CLASS}`))
      .find(Boolean);
    onRemove();
    neighbour?.focus();
  };

  return (
    <span ref={chipRef} className="ui-chip">
      <Icon source={icon} className="ui-chip__icon" />
      <span className="ui-chip__label">{children}</span>
      <button
        type="button"
        className={REMOVE_CLASS}
        aria-label={`Retirer ${children}`}
        onClick={remove}
      >
        <span className="pi pi-times" aria-hidden="true" />
      </button>
    </span>
  );
}
