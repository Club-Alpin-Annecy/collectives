import LoginIsland from "@/islands/Auth/LoginIsland";
import type { LoginIslandProps } from "@/types/auth";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const baseProps: LoginIslandProps = {
  form: {
    id: "basic_form",
    action: "/auth/login?next=/collectives/9",
    method: "post",
    csrfToken: "csrf-token",
    genericError: null,
    submitName: "submit_button",
    submitLabel: "Se connecter",
    fields: [
      {
        name: "login",
        id: "login",
        type: "text",
        label: "E-mail ou numéro de licence",
        placeholder: "name@mail.com",
        value: "",
        errors: [],
        required: true,
        autocomplete: "username",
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
  },
  messages: [],
  accounts: [],
  layout: {
    coverImageUrl: "/images/cover.jpg",
    coverPosition: 50,
    supportEmail: "support@example.org",
  },
  urls: {
    recover: "/auth/recover",
    signup: "/auth/signup",
  },
};

describe("LoginIsland", () => {
  it("renders title, fields, next action, and secondary links", () => {
    const { container } = render(<LoginIsland {...baseProps} />);

    expect(screen.getByRole("heading", { level: 1, name: "Se connecter" })).toBeDefined();
    expect(container.querySelector("form")?.getAttribute("action")).toBe(
      "/auth/login?next=/collectives/9",
    );
    expect(screen.getByLabelText(/E-mail ou numéro de licence/)).toBeDefined();
    expect(screen.getByLabelText(/Mot de passe/)).toBeDefined();
    expect(screen.getByLabelText(/Se souvenir de la connexion/)).toBeDefined();
    expect(screen.getByRole("link", { name: "Mot de passe oublié ?" }).getAttribute("href")).toBe(
      "/auth/recover",
    );
    expect(screen.getByRole("link", { name: "Créer un compte" }).getAttribute("href")).toBe(
      "/auth/signup",
    );
    expect(screen.getByRole("link", { name: "Besoin d'aide ?" }).getAttribute("href")).toBe(
      "mailto:support@example.org",
    );
  });

  it("renders flash error messages inside the card", () => {
    render(
      <LoginIsland
        {...baseProps}
        messages={[
          {
            category: "error",
            text: "Nom d'utilisateur ou mot de passe invalide.",
            isHtml: false,
          },
        ]}
      />,
    );

    expect(screen.getByRole("alert").textContent).toBe(
      "Nom d'utilisateur ou mot de passe invalide.",
    );
  });

  it("renders account selector and submits chosen license with kept password", () => {
    const props: LoginIslandProps = {
      ...baseProps,
      form: {
        ...baseProps.form,
        fields: baseProps.form.fields.map((field) =>
          field.name === "login"
            ? { ...field, value: "shared@example.org" }
            : field.name === "password"
              ? { ...field, value: "kept-password" }
              : field,
        ),
      },
      accounts: [
        { license: "740000000001", fullName: "Alice Martin" },
        { license: "740000000002", fullName: "Bob Martin" },
      ],
    };

    const { container } = render(<LoginIsland {...props} />);
    const formEl = container.querySelector("form") as HTMLFormElement;
    const submitSpy = vi.spyOn(formEl, "submit").mockImplementation(() => {});

    expect(screen.getByText("Merci de sélectionner votre compte.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Bob Martin" }));

    const loginInput = formEl.elements.namedItem("login") as HTMLInputElement;
    const passwordInput = formEl.elements.namedItem("password") as HTMLInputElement;
    expect(loginInput.value).toBe("740000000002");
    expect(passwordInput.value).toBe("kept-password");
    expect(submitSpy).toHaveBeenCalledTimes(1);
  });

  it("renders HTML error messages containing a recovery link", () => {
    render(
      <LoginIsland
        {...baseProps}
        messages={[
          {
            category: "error",
            text: "Compte non validé par mail. <a href='/auth/recover'>formulaire de récupération de compte</a>",
            isHtml: true,
          },
        ]}
      />,
    );

    expect(
      screen
        .getByRole("link", { name: "formulaire de récupération de compte" })
        .getAttribute("href"),
    ).toBe("/auth/recover");
  });
});
