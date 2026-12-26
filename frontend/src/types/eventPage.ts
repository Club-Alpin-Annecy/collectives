export type RegistrationCardState =
  | "no_online_registration"
  | "not_yet_open"
  | "open"
  | "online_quota_reached"
  | "waiting_list_only"
  | "full_waiting_list_open"
  | "full"
  | "closed"
  | "not_authenticated"
  | "missing_phone"
  | "conditions_not_met"
  | "suspended"
  | "no_applicable_price"
  | "is_leader"
  | "registered"
  | "payment_to_choose"
  | "payment_pending"
  | "waiting"
  | "license_renewal"
  | "co_leader"
  | "rejected"
  | "unregistered"
  | "cancelled"
  | "past";

export interface EventPageIcon {
  src: string;
  title: string;
}

export interface EventPagePerson {
  id: number;
  name: string;
  role: string;
  avatarUrl: string;
  profileUrl: string | null;
}

export interface EventPagePriceRow {
  itemTitle: string;
  priceTitle: string;
  amountFormatted: string;
  meta: string[];
  userGroupTextHtml: string | null;
}

export interface EventPageFile {
  name: string;
  sizeFormatted: string;
  url: string;
}

export interface EventPageAnswer {
  questionTitle: string;
  value: string;
}

export interface EventPagePaymentOption {
  id: string;
  name: string;
  value: string;
  label: string;
  checked: boolean;
}

export interface EventPagePaymentChoiceForm {
  actionUrl: string;
  isLeader: boolean;
  isFinalizing: boolean;
  label: string;
  options: EventPagePaymentOption[];
  acceptTermsName: string;
  acceptTermsHidden: boolean;
  acceptTermsChecked: boolean;
  acceptGuideName: string | null;
  acceptGuideChecked: boolean;
  submitName: string;
  submitLabel: string;
  paymentsTermsUrl: string;
  guideTermsUrl: string | null;
  guideTermsTitle: string | null;
}

export interface EventPagePendingPayment {
  id: number;
  amountFormatted: string;
  itemTitle: string;
  priceTitle: string;
  payUrl: string;
  isSubmittedToProcessor: boolean;
}

export interface EventPageConditions {
  licenseTypes: string | null;
  hasValidLicense: boolean;
  userGroupTextHtml: string | null;
  inUserGroup: boolean;
}

export interface EventPageIcons {
  back: string;
  calendar: string;
  time: string;
  document: string;
  arrowDown: string;
  alert: string;
  info: string;
  check: string;
  ribbon: string;
  card: string;
  refresh: string;
  exit: string;
}

export interface EventPageProps {
  id: number;
  title: string;
  descriptionRaw: string;
  renderedDescription: string;
  photoUrl: string | null;
  /** Lighter file of the same photo, for phones. */
  photoPhoneUrl: string | null;
  /** Larger file, for very wide screens. */
  photoWideUrl: string | null;
  /** Upright size of the original photo, when the server could read it. */
  photoWidth: number | null;
  photoHeight: number | null;
  backUrl: string;
  loginUrl: string;
  startIsoDate: string;
  endIsoDate: string;
  startTimeStr: string;
  endTimeStr: string;
  dateRangeLabel: string;
  startDateLabel: string;
  durationLabel: string;
  visibilityBadge: { label: string; variant: "info" | "success" } | null;
  statusBadge: { label: string; variant: "danger" | "warning" } | null;
  eventTypeIcon: EventPageIcon;
  eventTypeName: string;
  activityIcons: EventPageIcon[];
  tags: EventPageIcon[];
  numSlots: number;
  numOnlineSlots: number;
  numWaitingList: number;
  takenSlots: number;
  pendingCount: number;
  onlineFreeSlots: number;
  freeSlots: number;
  emptySlotsToShow: number;
  hasFreeSlots: boolean;
  hasFreeOnlineSlots: boolean;
  hasFreeWaitingSlots: boolean;
  showWaitingBlock: boolean;
  registrationOpenRangeLabel: string | null;
  registrationOpenDateShort: string | null;
  registrationCloseDateShort: string | null;
  registrationCloseDateTimeLabel: string | null;
  minPriceLabel: string | null;
  requiresPayment: boolean;
  leaders: EventPagePerson[];
  coleaders: EventPagePerson[];
  participants: EventPagePerson[];
  waitingParticipants: EventPagePerson[];
  prices: EventPagePriceRow[];
  files: EventPageFile[];
  userAnswers: EventPageAnswer[];
  retexHtml: string | null;
  cardState: RegistrationCardState;
  csrfToken: string;
  selfRegisterUrl: string;
  paymentChoicesUrl: string;
  selfUnregisterUrl: string;
  forceSyncUrl: string;
  paymentsTermsUrl: string;
  guideTermsUrl: string | null;
  guideTermsTitle: string | null;
  canUnregister: boolean;
  isLateUnregister: boolean;
  enableSanctions: boolean;
  needsLicenseRenewal: boolean;
  suspensionEndDateLabel: string | null;
  badPhoneMessages: string[];
  conditions: EventPageConditions;
  upcomingPriceChoices: string[];
  countdownSeconds: number | null;
  cardStateAtOpening: RegistrationCardState | null;
  paymentChoiceForm: EventPagePaymentChoiceForm | null;
  pendingPayments: EventPagePendingPayment[];
  icons: EventPageIcons;
}
