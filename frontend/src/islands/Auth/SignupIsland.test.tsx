import SignupIsland from "@/islands/Auth/SignupIsland";
import type { SignupIslandProps } from "@/types/auth";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

const extranetProps: SignupIslandProps = {
  mode: "extranet-signup",
  title: "Inscrivez-vous sur les Collectives du CAF",
  subtitle: "Pour participer aux activités du Club Alpin d'Annecy dès à présent",
  errorMustActivate: false,
  form: {
    id: "basic_form",
    action: "/auth/signup",
    method: "post",
    csrfToken: "csrf-signup",
    genericError: null,
    submitName: "submit",
    submitLabel: "Créer le compte",
    fields: [
      {
        name: "mail",
        id: "mail",
        type: "email",
        label: "Adresse e-mail",
        value: "",
        errors: [],
        required: true,
        autocomplete: "email",
        placeholder: "name@mail.com",
        description: "Utilisée lors de votre (ré-)inscription FFCAM",
      },
      {
        name: "license",
        id: "license",
        type: "text",
        label: "Numéro de licence",
        value: "",
        errors: [],
        required: true,
        inputMode: "numeric",
        placeholder: "7400XXXXXXXX",
        description: "12 chiffres commencant par '7400'",
      },
      {
        name: "date_of_birth",
        id: "date_of_birth",
        type: "date",
        label: "Date de naissance",
        value: "",
        errors: [],
        required: true,
        autocomplete: "bday",
      },
    ],
  },
  messages: [],
  layout: {
    coverImageUrl: "/images/cover.jpg",
    coverPosition: 50,
    supportEmail: "support@example.org",
  },
  urls: {
    signup: "/auth/signup",
    recover: "/auth/recover",
    legal: "/legal",
  },
};

describe("SignupIsland", () => {
  it("renders extranet signup mode with footer links and mobile keyboard attributes", () => {
    render(<SignupIsland {...extranetProps} />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Inscrivez-vous sur les Collectives du CAF" }),
    ).toBeDefined();
    expect(screen.getByLabelText(/Numéro de licence/).getAttribute("inputmode")).toBe("numeric");
    expect(screen.getByLabelText(/Adresse e-mail/).getAttribute("autocomplete")).toBe("email");
    expect(screen.getByRole("button", { name: "Créer le compte" })).toBeDefined();
    expect(
      screen.getByRole("link", { name: "récupérer un compte existant" }).getAttribute("href"),
    ).toBe("/auth/recover");
    expect(screen.getByRole("link", { name: "contacter le support" }).getAttribute("href")).toBe(
      "mailto:support@example.org",
    );
    expect(
      screen.getByRole("link", { name: "conditions d'utilisation" }).getAttribute("href"),
    ).toBe("/legal");
    expect(
      screen.getByRole("link", { name: "politique de confidentialité" }).getAttribute("href"),
    ).toBe("/legal");
  });

  it("renders local signup mode in a two-column desktop grid with honeypot hidden", () => {
    const localProps: SignupIslandProps = {
      ...extranetProps,
      mode: "local-signup",
      form: {
        ...extranetProps.form,
        fields: [
          ...extranetProps.form.fields,
          {
            name: "first_name",
            id: "first_name",
            type: "text",
            label: "Prénom",
            value: "",
            errors: [],
            required: true,
          },
          {
            name: "last_name",
            id: "last_name",
            type: "text",
            label: "Nom",
            value: "",
            errors: [],
            required: true,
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
        ],
      },
    };

    const { container } = render(<SignupIsland {...localProps} />);
    expect(container.querySelector(".auth-card--extra-wide")).not.toBeNull();
    expect(container.querySelector(".auth-form__fields--grid")).not.toBeNull();
    expect(container.querySelectorAll(".auth-form__half").length).toBe(4);
    expect(container.querySelector(".auth-honeypot input")?.getAttribute("name")).toBe("username");
  });

  it("renders recover mode with info box and error_must_activate link", () => {
    render(
      <SignupIsland
        {...extranetProps}
        mode="recover"
        title="Récupérer mon compte"
        subtitle={undefined}
        errorMustActivate={true}
        form={{
          ...extranetProps.form,
          action: "/auth/recover",
          submitLabel: "Récupérer le compte",
        }}
      />,
    );

    expect(screen.getByRole("heading", { level: 1, name: "Récupérer mon compte" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Récupérer le compte" })).toBeDefined();
    expect(screen.getByRole("alert").textContent).toContain(
      "Aucun compte Collectives n'est associé",
    );
    expect(
      screen.getByRole("link", { name: "cliquez ici pour le créer." }).getAttribute("href"),
    ).toBe("/auth/signup");
    expect(
      screen.getByRole("link", { name: "rendez-vous sur cette page" }).getAttribute("href"),
    ).toBe("/auth/signup");
  });

  it("renders generic_error and flash messages", () => {
    render(
      <SignupIsland
        {...extranetProps}
        messages={[
          {
            category: "error",
            text: "Impossible de se connecter à l'extranet, veuillez réessayer ultérieurement",
            isHtml: false,
          },
        ]}
        form={{
          ...extranetProps.form,
          genericError: "Ce numéro de licence appartient à un autre club",
        }}
      />,
    );

    const alerts = screen.getAllByRole("alert");
    expect(alerts).toHaveLength(2);
    expect(alerts[0].textContent).toContain("Impossible de se connecter à l'extranet");
    expect(alerts[1].textContent).toContain("Ce numéro de licence appartient à un autre club");
  });
});
