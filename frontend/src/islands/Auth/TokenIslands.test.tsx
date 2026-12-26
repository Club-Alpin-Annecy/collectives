import CheckTokenIsland from "@/islands/Auth/CheckTokenIsland";
import ProcessConfirmationIsland from "@/islands/Auth/ProcessConfirmationIsland";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

const layout = {
  coverImageUrl: "/images/cover.jpg",
  coverPosition: 50,
  supportEmail: "support@example.org",
};

describe("CheckTokenIsland", () => {
  it("renders pending spinner, message, reload link, and support mailto", () => {
    render(
      <CheckTokenIsland messages={[]} layout={layout} reloadUrl="/auth/check_token/740000000001" />,
    );

    expect(screen.getByRole("heading", { level: 1, name: "Vérification d'email" })).toBeDefined();
    expect(screen.getByText("Envoi de l'e-mail de confirmation…")).toBeDefined();
    expect(screen.getByRole("link", { name: /Cliquez ici si la page/ }).getAttribute("href")).toBe(
      "/auth/check_token/740000000001",
    );
    expect(screen.getByRole("link", { name: "Contacter le support" }).getAttribute("href")).toBe(
      "mailto:support@example.org",
    );
  });
});

describe("ProcessConfirmationIsland", () => {
  it("renders activation form with password toggles and legal checkbox", () => {
    const { container } = render(
      <ProcessConfirmationIsland
        title="Création de compte"
        isRecover={false}
        messages={[]}
        layout={layout}
        form={{
          id: "basic_form",
          action: "/auth/process_confirmation/tok-123",
          method: "post",
          csrfToken: "csrf-tok",
          genericError: null,
          submitName: "submit",
          submitLabel: "Créer le compte",
          fields: [
            {
              name: "password",
              id: "password",
              type: "password",
              label: "Choisissez un mot de passe",
              value: "",
              errors: [],
              required: true,
              autocomplete: "new-password",
              passwordReveal: true,
            },
            {
              name: "confirm",
              id: "confirm",
              type: "password",
              label: "Confirmation du mot de passe",
              value: "",
              errors: [],
              required: true,
              autocomplete: "new-password",
              passwordReveal: true,
            },
            {
              name: "legal_accepted",
              id: "legal_accepted",
              type: "checkbox",
              label: 'J\'accepte les <a href="/legal">conditions</a>',
              labelIsHtml: true,
              value: false,
              errors: [],
              required: true,
            },
          ],
        }}
      />,
    );

    expect(screen.getByRole("heading", { level: 1, name: "Création de compte" })).toBeDefined();
    expect(container.querySelector(".auth-card--wide")).not.toBeNull();
    expect(screen.getAllByRole("button", { name: "Afficher le mot de passe" })).toHaveLength(2);
    expect(screen.getByRole("link", { name: "conditions" }).getAttribute("href")).toBe("/legal");
    expect(screen.getByRole("button", { name: "Créer le compte" })).toBeDefined();
  });

  it("renders recovery form in narrow card without legal checkbox", () => {
    const { container } = render(
      <ProcessConfirmationIsland
        title="Récupération de compte"
        isRecover={true}
        messages={[{ category: "error", text: "Erreur extranet", isHtml: false }]}
        layout={layout}
        form={{
          id: "basic_form",
          action: "/auth/process_confirmation/tok-456",
          method: "post",
          csrfToken: "csrf-tok",
          genericError: null,
          submitName: "submit",
          submitLabel: "Récupérer le compte",
          fields: [
            {
              name: "password",
              id: "password",
              type: "password",
              label: "Nouveau mot de passe",
              value: "",
              errors: [],
              required: false,
              autocomplete: "new-password",
              passwordReveal: true,
            },
          ],
        }}
      />,
    );

    expect(screen.getByRole("heading", { level: 1, name: "Récupération de compte" })).toBeDefined();
    expect(container.querySelector(".auth-card--narrow")).not.toBeNull();
    expect(screen.getByRole("alert").textContent).toBe("Erreur extranet");
  });
});
