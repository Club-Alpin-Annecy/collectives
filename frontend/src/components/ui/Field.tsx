import "./ui.scss";
import { classNames } from "primereact/utils";
import { type ReactElement, type ReactNode, createContext, useContext } from "react";

interface ControlAttributes {
  id?: string;
  required?: boolean;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}

const FieldContext = createContext<ControlAttributes>({});

/** Attributes given by the surrounding Field; those set on the control itself win. */
export function useFieldControl(own: Omit<ControlAttributes, "aria-invalid">): ControlAttributes {
  const field = useContext(FieldContext);
  return {
    id: own.id ?? field.id,
    required: own.required ?? field.required,
    "aria-describedby": own["aria-describedby"] ?? field["aria-describedby"],
    "aria-invalid": field["aria-invalid"],
  };
}

export interface FieldMessagesProps {
  help?: ReactNode;
  error?: string | string[];
}

function errorList(error: FieldMessagesProps["error"]): string[] {
  return (Array.isArray(error) ? error : [error]).filter((message) => message !== undefined);
}

/** Attributes linking the control `id` to its help and error messages. */
export function describeControl(id: string, { help, error }: FieldMessagesProps) {
  const invalid = errorList(error).length > 0;
  return {
    "aria-describedby":
      classNames({ [`${id}-help`]: Boolean(help), [`${id}-error`]: invalid }) || undefined,
    "aria-invalid": invalid || undefined,
  };
}

/** Help and error messages of the control `id`. */
export function FieldMessages({ id, help, error }: FieldMessagesProps & { id: string }) {
  const errors = errorList(error);
  return (
    <>
      {help && (
        <p id={`${id}-help`} className="ui-field__help">
          {help}
        </p>
      )}
      {errors.length > 0 && (
        <div id={`${id}-error`} className="ui-field__error" role="alert">
          {errors.map((message) => (
            <p key={message}>{message}</p>
          ))}
        </div>
      )}
    </>
  );
}

/** Mark of a mandatory field; the control carries the `required` attribute. */
export function RequiredMark() {
  return (
    <span className="ui-field__required" aria-hidden="true">
      {" *"}
    </span>
  );
}

interface FieldProps extends FieldMessagesProps {
  /** Id of the control, which gets it from here. */
  id: string;
  label: ReactNode;
  required?: boolean;
  className?: string;
  /** A single control. */
  children: ReactElement;
}

/** Label, help and error around a control. */
export function Field({ id, label, help, error, required, className, children }: FieldProps) {
  const control = { id, required, ...describeControl(id, { help, error }) };
  return (
    <div className={classNames("ui-field", className)}>
      <label className="ui-field__label" htmlFor={id}>
        {label}
        {required && <RequiredMark />}
      </label>
      <FieldContext.Provider value={control}>{children}</FieldContext.Provider>
      <FieldMessages id={id} help={help} error={error} />
    </div>
  );
}
