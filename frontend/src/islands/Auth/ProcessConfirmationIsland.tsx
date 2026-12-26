import { AuthForm } from "@/islands/Auth/AuthForm";
import { AuthLayout } from "@/islands/Auth/AuthLayout";
import type { ProcessConfirmationIslandProps } from "@/types/auth";

/**
 * Account activation or password reset confirmation form rendered inside the
 * shared cover-photo auth card.
 */
export default function ProcessConfirmationIsland({
  form,
  messages,
  layout,
  title,
  isRecover,
}: ProcessConfirmationIslandProps) {
  return (
    <AuthLayout
      title={title}
      coverImageUrl={layout.coverImageUrl}
      coverPosition={layout.coverPosition}
      variant={isRecover ? "narrow" : "wide"}
      messages={messages}
      genericError={form.genericError}
      footer={
        <p>
          Besoin d'aide ? <a href={`mailto:${layout.supportEmail}`}>Contacter le support</a>.
        </p>
      }
    >
      <AuthForm form={form} />
    </AuthLayout>
  );
}
