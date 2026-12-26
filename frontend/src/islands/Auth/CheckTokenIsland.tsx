import { AuthLayout } from "@/islands/Auth/AuthLayout";
import type { CheckTokenIslandProps } from "@/types/auth";

/**
 * Pending confirmation email screen shown while the background worker sends
 * the verification email. The page reloads automatically every 2 seconds via
 * a meta refresh tag.
 */
export default function CheckTokenIsland({ messages, layout, reloadUrl }: CheckTokenIslandProps) {
  return (
    <AuthLayout
      title="Vérification d'email"
      coverImageUrl={layout.coverImageUrl}
      coverPosition={layout.coverPosition}
      variant="narrow"
      messages={messages}
      footer={
        <p>
          Besoin d'aide ? <a href={`mailto:${layout.supportEmail}`}>Contacter le support</a>.
        </p>
      }
    >
      <output className="auth-pending">
        <span className="pi pi-spin pi-spinner auth-pending__spinner" aria-hidden="true" />
        <p className="auth-pending__status">Envoi de l'e-mail de confirmation…</p>
        <p className="auth-pending__text">
          Un e-mail de confirmation est en train de vous être envoyé. Merci de patienter.
          <br />
          Cela peut prendre jusqu'à 30 secondes.
        </p>
        <a href={reloadUrl} className="auth-pending__reload">
          Cliquez ici si la page ne se recharge pas régulièrement.
        </a>
      </output>
    </AuthLayout>
  );
}
