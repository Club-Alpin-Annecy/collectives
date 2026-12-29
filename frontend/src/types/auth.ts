export type AuthFieldType =
  | "text"
  | "email"
  | "password"
  | "date"
  | "checkbox"
  | "select"
  | "hidden";

export interface AuthFieldChoice {
  value: string;
  label: string;
}

export interface AuthFormField {
  name: string;
  id: string;
  type: AuthFieldType;
  label: string;
  labelIsHtml?: boolean;
  value: string | boolean;
  errors: string[];
  required: boolean;
  description?: string;
  autocomplete?: string;
  inputMode?: "text" | "email" | "numeric" | "tel" | "url" | "search" | "none" | "decimal";
  placeholder?: string;
  pattern?: string;
  passwordReveal?: boolean;
  className?: string;
  ariaHidden?: string;
  tabIndex?: number;
  choices?: AuthFieldChoice[];
}

export interface SerializedFormProps {
  id: string;
  action: string;
  method: "post";
  csrfToken: string;
  genericError: string | null;
  fields: AuthFormField[];
  submitName: string | null;
  submitLabel: string | null;
}

export interface FlashMessage {
  category: string;
  text: string;
  isHtml: boolean;
}

export interface AuthAccountChoice {
  license: string;
  fullName: string;
}

export interface AuthLayoutConfig {
  coverImageUrl: string;
  coverPosition: number;
  supportEmail: string;
}

export interface LoginIslandProps {
  form: SerializedFormProps;
  messages: FlashMessage[];
  accounts: AuthAccountChoice[];
  layout: AuthLayoutConfig;
  urls: {
    recover: string;
    signup: string;
  };
}

export interface SignupIslandProps {
  form: SerializedFormProps;
  messages: FlashMessage[];
  layout: AuthLayoutConfig;
  mode: "extranet-signup" | "local-signup" | "recover";
  title: string;
  subtitle?: string;
  errorMustActivate: boolean;
  urls: {
    signup: string;
    recover: string;
    legal: string;
  };
}

export interface CheckTokenIslandProps {
  messages: FlashMessage[];
  layout: AuthLayoutConfig;
  reloadUrl: string;
}

export interface ProcessConfirmationIslandProps {
  form: SerializedFormProps;
  messages: FlashMessage[];
  layout: AuthLayoutConfig;
  title: string;
  isRecover: boolean;
}
