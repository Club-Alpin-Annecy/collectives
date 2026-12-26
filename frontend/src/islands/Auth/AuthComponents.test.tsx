import { AuthForm } from "@/islands/Auth/AuthForm";
import { AuthLayout } from "@/islands/Auth/AuthLayout";
import { FlashMessages } from "@/islands/Auth/FlashMessages";
import type { SerializedFormProps } from "@/types/auth";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

const baseForm: SerializedFormProps = {
  id: "basic_form",
  action: "/auth/login?next=/collectives/12",
  method: "post",
  csrfToken: "csrf-123",
  genericError: null,
  submitName: "submit_button",
  submitLabel: "Se connecter",
  fields: [
    {
      name: "login",
      id: "login",
      type: "text",
      label: "E-mail ou numéro de licence",
      value: "",
      errors: [],
      required: true,
      autocomplete: "username",
      description: "Identifiant de connexion",
    },
    {
      name: "password",
      id: "password",
      type: "password",
      label: "Mot de passe",
      value: "",
      errors: [],
      required: true,
      autocomplete: "current-password",
      passwordReveal: true,
    },
    {
      name: "remember_me",
      id: "remember_me",
      type: "checkbox",
      label: "Se souvenir de la connexion",
      value: false,
      errors: [],
      required: false,
    },
  ],
};

describe("FlashMessages", () => {
  it("renders plain text without interpreting HTML and renders trusted Markup as HTML", () => {
    render(
      <FlashMessages
        messages={[
          { category: "error", text: "<b>Not HTML</b>", isHtml: false },
          {
            category: "warning",
            text: 'Voir <a href="/auth/recover">récupération</a>',
            isHtml: true,
          },
          { category: "success", text: "Compte créé", isHtml: false },
        ]}
        genericError="Licence inactive"
      />,
    );

    expect(screen.getByText("<b>Not HTML</b>")).toBeDefined();
    expect(screen.getByRole("link", { name: "récupération" }).getAttribute("href")).toBe(
      "/auth/recover",
    );
    expect(screen.getByText("Compte créé")).toBeDefined();
    expect(screen.getByText("Licence inactive")).toBeDefined();
    expect(screen.getAllByRole("alert")).toHaveLength(2);
    expect(screen.getAllByRole("status")).toHaveLength(2);
  });

  it("renders nothing when there are no messages or errors", () => {
    const { container } = render(<FlashMessages messages={[]} />);
    expect(container.firstChild).toBeNull();
  });
});

describe("AuthLayout", () => {
  it("renders cover background, title, subtitle, messages, content, and footer", () => {
    render(
      <AuthLayout
        title="Se connecter"
        subtitle="Club Alpin d'Annecy"
        coverImageUrl="/images/cover.jpg"
        coverPosition={35}
        variant="narrow"
        messages={[{ category: "info", text: "Bienvenue", isHtml: false }]}
        footer={<a href="/signup">Pas encore de compte ?</a>}
      >
        <p>Form body</p>
      </AuthLayout>,
    );

    expect(screen.getByRole("heading", { level: 1, name: "Se connecter" })).toBeDefined();
    expect(screen.getByText("Club Alpin d'Annecy")).toBeDefined();
    expect(screen.getByText("Bienvenue")).toBeDefined();
    expect(screen.getByText("Form body")).toBeDefined();
    expect(screen.getByRole("link", { name: "Pas encore de compte ?" })).toBeDefined();
  });
});

describe("AuthForm", () => {
  it("renders real POST form with CSRF token, labels, help text, and action", () => {
    const { container } = render(<AuthForm form={baseForm} />);
    const formEl = container.querySelector("form");
    expect(formEl?.getAttribute("method")).toBe("post");
    expect(formEl?.getAttribute("action")).toBe("/auth/login?next=/collectives/12");

    const csrf = container.querySelector('input[name="csrf_token"]') as HTMLInputElement;
    expect(csrf.value).toBe("csrf-123");

    const loginInput = screen.getByLabelText(/E-mail ou numéro de licence/);
    expect(loginInput.getAttribute("autocomplete")).toBe("username");
    expect(loginInput.getAttribute("aria-describedby")).toBe("login-help");
    expect(screen.getByText("Identifiant de connexion").id).toBe("login-help");
  });

  it("toggles password visibility with accessible button state", () => {
    render(<AuthForm form={baseForm} />);

    const passwordInput = screen.getByLabelText(/Mot de passe/) as HTMLInputElement;
    const toggle = screen.getByRole("button", { name: "Afficher le mot de passe" });
    expect(passwordInput.type).toBe("password");
    expect(toggle.getAttribute("aria-pressed")).toBe("false");

    fireEvent.click(toggle);
    expect(passwordInput.type).toBe("text");
    expect(toggle.getAttribute("aria-pressed")).toBe("true");
    expect(toggle.getAttribute("aria-label")).toBe("Masquer le mot de passe");

    fireEvent.click(toggle);
    expect(passwordInput.type).toBe("password");
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
  });

  it("focuses the first invalid field and sets aria-invalid and aria-describedby", () => {
    const invalidForm: SerializedFormProps = {
      ...baseForm,
      fields: baseForm.fields.map((field) =>
        field.name === "login"
          ? { ...field, errors: ["Ce champ est requis."] }
          : field.name === "password"
            ? { ...field, errors: ["Mot de passe requis."] }
            : field,
      ),
    };

    render(<AuthForm form={invalidForm} />);

    const loginInput = screen.getByLabelText(/E-mail ou numéro de licence/);
    const passwordInput = screen.getByLabelText(/Mot de passe/);
    expect(document.activeElement).toBe(loginInput);
    expect(loginInput.getAttribute("aria-invalid")).toBe("true");
    expect(loginInput.getAttribute("aria-describedby")).toBe("login-help login-error");
    expect(passwordInput.getAttribute("aria-invalid")).toBe("true");
    expect(passwordInput.getAttribute("aria-describedby")).toBe("password-error");
    expect(screen.getByText("Ce champ est requis.")).toBeDefined();
    expect(screen.getByText("Mot de passe requis.")).toBeDefined();
  });

  it("renders select, date, hidden, honeypot, and HTML checkbox label", () => {
    const form: SerializedFormProps = {
      ...baseForm,
      fields: [
        {
          name: "hidden_id",
          id: "hidden_id",
          type: "hidden",
          label: "",
          value: "42",
          errors: [],
          required: false,
        },
        {
          name: "username",
          id: "username",
          type: "text",
          label: "Nom d'utilisateur",
          value: "",
          errors: [],
          required: false,
          className: "hp-input",
          ariaHidden: "true",
          tabIndex: -1,
        },
        {
          name: "gender",
          id: "gender",
          type: "select",
          label: "Genre",
          value: "1",
          errors: [],
          required: true,
          choices: [
            { value: "0", label: "Inconnu" },
            { value: "1", label: "Femme" },
          ],
        },
        {
          name: "date_of_birth",
          id: "date_of_birth",
          type: "date",
          label: "Date de naissance",
          value: "1990-05-17",
          errors: [],
          required: true,
          autocomplete: "bday",
        },
        {
          name: "legal_accepted",
          id: "legal_accepted",
          type: "checkbox",
          label: 'Accepter les <a href="/legal">mentions légales</a>',
          labelIsHtml: true,
          value: false,
          errors: [],
          required: true,
        },
      ],
    };

    const { container } = render(
      <AuthForm form={form} halfWidthFields={new Set(["gender", "date_of_birth"])} />,
    );

    const hidden = container.querySelector('input[name="hidden_id"]') as HTMLInputElement;
    expect(hidden.value).toBe("42");

    const honeypot = container.querySelector('input[name="username"]') as HTMLInputElement;
    expect(honeypot.getAttribute("aria-hidden")).toBe("true");
    expect(honeypot.tabIndex).toBe(-1);

    expect((screen.getByLabelText(/Genre/) as HTMLInputElement).value).toBe("Femme");
    expect((screen.getByLabelText(/Date de naissance/) as HTMLInputElement).value).toBe(
      "17/05/1990",
    );

    // The names and formats expected by WTForms
    const sent = new FormData(container.querySelector("form") as HTMLFormElement);
    expect(Object.fromEntries(sent)).toEqual({
      csrf_token: "csrf-123",
      hidden_id: "42",
      username: "",
      gender: "1",
      date_of_birth: "1990-05-17",
    });

    expect(screen.getByRole("link", { name: "mentions légales" }).getAttribute("href")).toBe(
      "/legal",
    );
  });
});
