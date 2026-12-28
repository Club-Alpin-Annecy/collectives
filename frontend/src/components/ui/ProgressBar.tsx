import "./ui.scss";
import { classNames } from "primereact/utils";

interface ProgressBarProps {
  value: number;
  max: number;
  tone?: "default" | "warning" | "danger" | "neutral";
  className?: string;
}

/**
 * Thin horizontal bar showing `value` out of `max`.
 *
 * Decorative: the figures must be written next to it.
 */
export function ProgressBar({ value, max, tone = "default", className }: ProgressBarProps) {
  const percent = max <= 0 ? 0 : Math.min(100, Math.floor((value * 100) / max));
  return (
    <div
      className={classNames("ui-progress", `ui-progress--${tone}`, className)}
      aria-hidden="true"
    >
      <i className="ui-progress__fill" style={{ width: `${percent}%` }} />
    </div>
  );
}
