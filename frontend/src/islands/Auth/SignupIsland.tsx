import { Notice } from "@/components/ui/Notice";
import { AuthForm } from "@/islands/Auth/AuthForm";
import { AuthLayout } from "@/islands/Auth/AuthLayout";
import type { SignupIslandProps } from "@/types/auth";

const LOCAL_HALF_WIDTH_FIELDS = new Set([
  "first_name",
  "last_name",
  "phone",
  "gender",
  "emergency_contact_name",
  "emergency_contact_phone",
  "license",
  "date_of_birth",
  "password",
  "confirm",
]);

/**
 * Signup (extranet or local) and account recovery page island rendering the
 * server-side WTForms form inside the shared cover-photo card.
 */
export default function SignupIsland({
  form,
  messages,
  layout,
  mode,
  title,
  subtitle,
  errorMustActivate,
  urls,
}: SignupIslandProps) {
  const isRecover = mode === "recover";
  const isLocal = mode === "local-signup";
  const variant = isLocal ? "extra-wide" : "wide";

  const footer = isRecover ? (
    <p>
      Impossible de récupérer votre compte ?{" "}
      <a href={`mailto:${layout.supportEmail}`}>Contacter le support</a>.
    </p>
  ) : (
    <>
      <p>
        Impossible de créer votre compte ? Vous souhaitez peut-être{" "}
        <a href={urls.recover}>récupérer un compte existant</a> ou{" "}
        <a href={`mailto:${layout.supportEmail}`}>contacter le support</a>.
      </p>
      <p>
        En vous inscrivant sur le site des collectives, vous acceptez les{" "}
        <a href={urls.legal}>conditions d'utilisation</a>. Consultez notre{" "}
        <a href={urls.legal}>politique de confidentialité</a>.
      </p>
    </>
  );

  return (
    <AuthLayout
      title={title}
      subtitle={subtitle}
      coverImageUrl={layout.coverImageUrl}
      coverPosition={layout.coverPosition}
      variant={variant}
      messages={messages}
      genericError={form.genericError}
      footer={footer}
    >
      {errorMustActivate && (
        <div className="auth-messages">
          <Notice variant="danger" live="alert">
            <strong>Erreur : </strong>
            Aucun compte Collectives n'est associé à cet email ou numéro de licence. Le compte
            Collectives est propre à ce site et est distinct du compte FFCAM ; si ce n'est pas déjà
            fait, <a href={urls.signup}>cliquez ici pour le créer.</a>
          </Notice>
        </div>
      )}

      <AuthForm form={form} halfWidthFields={isLocal ? LOCAL_HALF_WIDTH_FIELDS : undefined} />

      {isRecover && (
        <Notice className="auth-recover-info">
          Ce formulaire vous permet de réactiver un compte Collectives existant si vous en avez
          perdu le mot de passe, ainsi que de resynchroniser vos données si vous avez changé
          d'adresse email ou de numéro de licence (dans ce dernier cas, entrez le numéro le plus
          récent). Si vous n'avez jamais créé votre compte sur le site des Collectives,{" "}
          <a href={urls.signup}>rendez-vous sur cette page</a>.
        </Notice>
      )}
    </AuthLayout>
  );
}
