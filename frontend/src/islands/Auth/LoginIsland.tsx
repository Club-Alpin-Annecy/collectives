import { Button, ButtonLink } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { AuthForm } from "@/islands/Auth/AuthForm";
import { AuthLayout } from "@/islands/Auth/AuthLayout";
import type { LoginIslandProps } from "@/types/auth";
import { useRef } from "react";

/**
 * Login page island rendering the server-side WTForms login form inside the
 * shared cover-photo card, plus structured multi-account selection.
 */
export default function LoginIsland({ form, messages, accounts, layout, urls }: LoginIslandProps) {
  const formRef = useRef<HTMLFormElement>(null);

  const handleSelectAccount = (license: string) => {
    const formEl = formRef.current;
    if (!formEl) {
      return;
    }
    const loginInput = formEl.elements.namedItem("login") as HTMLInputElement | null;
    if (loginInput) {
      loginInput.value = license;
    }
    formEl.submit();
  };

  return (
    <AuthLayout
      title="Se connecter"
      coverImageUrl={layout.coverImageUrl}
      coverPosition={layout.coverPosition}
      variant="narrow"
      messages={messages}
      genericError={form.genericError}
    >
      {accounts.length > 0 && (
        <Notice live="status" className="auth-accounts">
          <p className="auth-accounts__prompt">Merci de sélectionner votre compte.</p>
          <div className="auth-accounts__list">
            {accounts.map((account) => (
              <Button
                key={account.license}
                variant="secondary"
                compact
                data-license={account.license}
                onClick={() => handleSelectAccount(account.license)}
              >
                {account.fullName}
              </Button>
            ))}
          </div>
        </Notice>
      )}

      <AuthForm form={form} formRef={formRef} />

      <ButtonLink variant="secondary" block className="auth-signup-link" href={urls.signup}>
        Créer un compte
      </ButtonLink>

      <div className="auth-links">
        <a href={urls.recover}>Mot de passe oublié ?</a>
        <a href={`mailto:${layout.supportEmail}`}>Besoin d'aide ?</a>
      </div>
    </AuthLayout>
  );
}
