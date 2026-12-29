import { FlashMessages } from "@/islands/Auth/FlashMessages";
import type { FlashMessage } from "@/types/auth";
import type { ReactNode } from "react";
import "./Auth.scss";

export type AuthCardVariant = "narrow" | "wide" | "extra-wide";

export interface AuthLayoutProps {
  title: string;
  subtitle?: string;
  coverImageUrl: string;
  coverPosition?: number;
  variant?: AuthCardVariant;
  messages?: FlashMessage[];
  genericError?: string | null;
  children: ReactNode;
  footer?: ReactNode;
}

/**
 * Shared full-bleed cover photo layout and centered card used by all auth pages.
 * On phone viewports, the photo sits as a banner above a full-width card.
 */
export function AuthLayout({
  title,
  subtitle,
  coverImageUrl,
  coverPosition = 50,
  variant = "narrow",
  messages,
  genericError,
  children,
  footer,
}: AuthLayoutProps) {
  const bgStyle = {
    backgroundImage: `url("${coverImageUrl}")`,
    backgroundPositionX: `${coverPosition}%`,
  };

  return (
    <div className="auth-page" style={bgStyle}>
      <div className="auth-page__mobile-banner" style={bgStyle} aria-hidden="true" />
      <div className={`auth-card auth-card--${variant}`}>
        <h1 className="auth-card__title">{title}</h1>
        {subtitle && <p className="auth-card__subtitle">{subtitle}</p>}
        <FlashMessages messages={messages} genericError={genericError} />
        <div className="auth-card__body">{children}</div>
        {footer && <div className="auth-card__footer">{footer}</div>}
      </div>
    </div>
  );
}
