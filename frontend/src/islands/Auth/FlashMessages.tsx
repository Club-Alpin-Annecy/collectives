import { Notice, type NoticeVariant } from "@/components/ui/Notice";
import type { FlashMessage } from "@/types/auth";

export interface FlashMessagesProps {
  messages?: FlashMessage[];
  genericError?: string | null;
}

const VARIANTS: Record<string, NoticeVariant> = {
  error: "danger",
  warning: "warning",
  success: "success",
};

/**
 * Renders server-flashed messages and form-level generic errors inside an auth card.
 * Only messages explicitly flagged `isHtml` (Flask `Markup`) are rendered as HTML.
 */
export function FlashMessages({ messages = [], genericError }: FlashMessagesProps) {
  if (messages.length === 0 && !genericError) {
    return null;
  }

  return (
    <div className="auth-messages">
      {messages.map((message, index) => {
        const variant = VARIANTS[message.category] ?? "info";
        return (
          <Notice
            key={`${variant}-${index}-${message.text.slice(0, 24)}`}
            variant={variant}
            live={variant === "danger" ? "alert" : "status"}
          >
            {message.isHtml ? (
              // biome-ignore lint/security/noDangerouslySetInnerHtml: Trusted server Markup flash message
              <span dangerouslySetInnerHTML={{ __html: message.text }} />
            ) : (
              message.text
            )}
          </Notice>
        );
      })}

      {genericError && (
        <Notice variant="danger" live="alert">
          <strong>Erreur : </strong>
          {genericError}
        </Notice>
      )}
    </div>
  );
}
