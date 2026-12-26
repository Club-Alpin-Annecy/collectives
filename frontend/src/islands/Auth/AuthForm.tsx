import { Button } from "@/components/ui/Button";
import { Checkbox } from "@/components/ui/Checkbox";
import { DatePicker } from "@/components/ui/DatePicker";
import { Field, RequiredMark } from "@/components/ui/Field";
import { Select } from "@/components/ui/Select";
import { PasswordInput, TextInput } from "@/components/ui/TextInput";
import type { AuthFormField, SerializedFormProps } from "@/types/auth";
import { type RefObject, useEffect, useState } from "react";

const FIRST_BIRTH_YEAR = 1900;

export interface AuthFormProps {
  form: SerializedFormProps;
  formRef?: RefObject<HTMLFormElement>;
  halfWidthFields?: ReadonlySet<string>;
}

function isHoneypotField(field: AuthFormField): boolean {
  return Boolean(field.className?.split(/\s+/).includes("hp-input"));
}

/** Parses the yyyy-mm-dd value sent by the server, in local time. */
function parseIsoDate(value: string): Date | null {
  const parts = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return parts && new Date(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3]));
}

function BirthDateInput({ field }: { field: AuthFormField }) {
  const [date, setDate] = useState(() => parseIsoDate(String(field.value)));
  return (
    <DatePicker
      name={field.name}
      value={date}
      onChange={setDate}
      yearRange={[FIRST_BIRTH_YEAR, new Date().getFullYear()]}
    />
  );
}

function CheckboxField({ field }: { field: AuthFormField }) {
  const label = field.labelIsHtml ? (
    <span
      // biome-ignore lint/security/noDangerouslySetInnerHtml: Trusted server Markup label (e.g. legal acceptance link)
      dangerouslySetInnerHTML={{ __html: field.label }}
    />
  ) : (
    <>
      {field.label}
      {field.required && <RequiredMark />}
    </>
  );
  return (
    <Checkbox
      id={field.id}
      name={field.name}
      label={label}
      help={field.description}
      error={field.errors}
      required={field.required}
      defaultChecked={Boolean(field.value)}
    />
  );
}

function FieldControl({ field }: { field: AuthFormField }) {
  const [value, setValue] = useState(String(field.value));
  const input = { name: field.name, value, onChange: setValue };

  if (field.type === "select") {
    return <Select {...input} options={field.choices ?? []} />;
  }
  if (field.type === "date") {
    return <BirthDateInput field={field} />;
  }
  const text = {
    ...input,
    placeholder: field.placeholder,
    pattern: field.pattern,
    autoComplete: field.autocomplete,
    inputMode: field.inputMode,
  };
  if (field.type === "password" && field.passwordReveal) {
    return <PasswordInput {...text} />;
  }
  return <TextInput {...text} type={field.type} />;
}

/**
 * Renders a server-serialized WTForms form as a real HTML POST form with CSRF,
 * accessible labels, descriptions, field errors, password visibility toggles,
 * and automatic focus on the first invalid field.
 */
export function AuthForm({ form, formRef, halfWidthFields }: AuthFormProps) {
  useEffect(() => {
    const firstErrorField = form.fields.find(
      (field) => field.type !== "hidden" && !isHoneypotField(field) && field.errors.length > 0,
    );
    if (firstErrorField) {
      document.getElementById(firstErrorField.id)?.focus();
    }
  }, [form.fields]);

  const renderField = (field: AuthFormField) => {
    if (field.type === "hidden") {
      return (
        <input
          key={field.name}
          type="hidden"
          id={field.id}
          name={field.name}
          value={String(field.value)}
        />
      );
    }
    if (isHoneypotField(field)) {
      return (
        <div key={field.name} className="auth-honeypot" aria-hidden="true">
          <input
            type="text"
            id={field.id}
            name={field.name}
            className={field.className}
            defaultValue={String(field.value)}
            autoComplete="off"
            tabIndex={field.tabIndex ?? -1}
            aria-hidden="true"
          />
        </div>
      );
    }
    if (field.type === "checkbox") {
      return <CheckboxField key={field.name} field={field} />;
    }
    return (
      <Field
        key={field.name}
        id={field.id}
        label={field.label}
        help={field.description}
        error={field.errors}
        required={field.required}
        className={halfWidthFields?.has(field.name) ? "auth-form__half" : undefined}
      >
        <FieldControl field={field} />
      </Field>
    );
  };

  return (
    <form
      ref={formRef}
      action={form.action}
      method={form.method}
      id={form.id}
      className="auth-form"
    >
      {form.csrfToken && <input type="hidden" name="csrf_token" value={form.csrfToken} />}

      <div
        className={
          halfWidthFields ? "auth-form__fields auth-form__fields--grid" : "auth-form__fields"
        }
      >
        {form.fields.map(renderField)}
      </div>

      {form.submitLabel && (
        <Button type="submit" name={form.submitName ?? undefined} block>
          {form.submitLabel}
        </Button>
      )}
    </form>
  );
}
