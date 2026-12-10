import { env } from "../config/env";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  role: string;
  campus_id: string | null;
  status: string;
  email_verified: boolean;
  created_at: string;
}

export interface AuthMessageResponse {
  message: string;
  user: UserPublic | null;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly statusCode?: number
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function getCsrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|;\s*)lostlens_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const csrfToken = ["POST", "PUT", "PATCH", "DELETE"].includes(method) ? getCsrfToken() : null;

  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      ...(init.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export async function fetchHealth(baseUrl: string = env.apiBaseUrl): Promise<HealthResponse> {
  const response = await fetch(`${baseUrl}/health`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new ApiError(`Health check failed with status ${response.status}`, response.status);
  }
  return (await response.json()) as HealthResponse;
}

export function registerUser(payload: {
  full_name: string;
  email: string;
  password: string;
  campus_id?: string | null;
}): Promise<AuthMessageResponse> {
  return requestJson<AuthMessageResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload: { email: string; password: string }): Promise<AuthMessageResponse> {
  return requestJson<AuthMessageResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function logoutUser(): Promise<AuthMessageResponse> {
  return requestJson<AuthMessageResponse>("/auth/logout", {
    method: "POST",
  });
}

export function fetchMe(): Promise<UserPublic> {
  return requestJson<UserPublic>("/auth/me", { method: "GET" });
}

export function updateProfile(full_name: string): Promise<UserPublic> {
  return requestJson<UserPublic>("/auth/profile", {
    method: "PATCH",
    body: JSON.stringify({ full_name }),
  });
}

export interface ItemImagePublic {
  id: string;
  mime_type: string;
  is_primary: boolean;
  created_at: string;
}

export interface LostReportPublic {
  id: string;
  title: string;
  category: string;
  color: string;
  brand: string | null;
  description: string;
  last_seen_location: string;
  last_seen_at: string;
  campus_id: string | null;
  status: string;
  created_at: string;
  is_owner: boolean;
  images: ItemImagePublic[];
}

export interface FoundReportPublic {
  id: string;
  title: string;
  category: string;
  color: string;
  brand: string | null;
  description: string;
  found_location: string;
  found_at: string;
  campus_id: string | null;
  status: string;
  created_at: string;
  is_owner: boolean;
  images: ItemImagePublic[];
}

export interface PaginatedReports<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export function createLostReport(payload: {
  title: string;
  description: string;
  category: string;
  color: string;
  brand?: string | null;
  last_seen_location: string;
  last_seen_at: string;
  campus_id?: string | null;
}): Promise<LostReportPublic> {
  return requestJson<LostReportPublic>("/reports/lost", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createFoundReport(payload: {
  title: string;
  description: string;
  category: string;
  color: string;
  brand?: string | null;
  found_location: string;
  found_at: string;
  campus_id?: string | null;
}): Promise<FoundReportPublic> {
  return requestJson<FoundReportPublic>("/reports/found", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listLostReports(params: Record<string, string | number | boolean | undefined>): Promise<PaginatedReports<LostReportPublic>> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  });
  return requestJson<PaginatedReports<LostReportPublic>>(`/reports/lost?${qs.toString()}`);
}

export function listFoundReports(params: Record<string, string | number | boolean | undefined>): Promise<PaginatedReports<FoundReportPublic>> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  });
  return requestJson<PaginatedReports<FoundReportPublic>>(`/reports/found?${qs.toString()}`);
}

export function getLostReport(id: string): Promise<LostReportPublic> {
  return requestJson<LostReportPublic>(`/reports/lost/${id}`);
}

export function getFoundReport(id: string): Promise<FoundReportPublic> {
  return requestJson<FoundReportPublic>(`/reports/found/${id}`);
}

export function updateLostReport(id: string, payload: Record<string, unknown>): Promise<LostReportPublic> {
  return requestJson<LostReportPublic>(`/reports/lost/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function updateFoundReport(id: string, payload: Record<string, unknown>): Promise<FoundReportPublic> {
  return requestJson<FoundReportPublic>(`/reports/found/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function uploadReportImage(
  reportType: "lost" | "found",
  reportId: string,
  file: File
): Promise<ItemImagePublic> {
  const form = new FormData();
  form.append("file", file);
  const csrfToken = getCsrfToken();
  const response = await fetch(`${env.apiBaseUrl}/reports/${reportType}/${reportId}/images`, {
    method: "POST",
    credentials: "include",
    headers: csrfToken ? { "X-CSRF-Token": csrfToken } : {},
    body: form,
  });
  if (!response.ok) {
    throw new ApiError(`Image upload failed (${response.status})`, response.status);
  }
  return (await response.json()) as ItemImagePublic;
}

export function reportImageUrl(imageId: string): string {
  return `${env.apiBaseUrl}/reports/images/${imageId}`;
}

export interface IntelligencePublicResponse {
  report_type: string;
  report_id: string;
  analysis_status: "pending" | "processing" | "completed" | "failed";
  vision_attributes?: {
    category: string;
    item_type: string;
    main_colors: string[];
    distinctive_features: string[];
    uncertainty_notes: string[];
    model_name: string;
  } | null;
  description_attributes?: {
    category: string;
    item_type: string;
    main_colors: string[];
    distinctive_characteristics: string[];
    uncertain_attributes: string[];
    model_name: string;
  } | null;
  error_message?: string | null;
}

export function getReportIntelligence(
  reportType: "lost" | "found",
  reportId: string
): Promise<IntelligencePublicResponse> {
  return requestJson<IntelligencePublicResponse>(`/intelligence/${reportType}/${reportId}`);
}

export function triggerReportIntelligence(
  reportType: "lost" | "found",
  reportId: string
): Promise<IntelligencePublicResponse> {
  return requestJson<IntelligencePublicResponse>(`/intelligence/${reportType}/${reportId}/analyze`, {
    method: "POST",
  });
}

export interface MatchCandidatePublic {
  id: string;
  lost_report_id: string;
  found_report_id: string;
  overall_rank_score: number;
  confidence_tier: string;
  status: string;
  explanation: string;
  signals: {
    text_similarity?: number | null;
    category_score?: number | null;
    item_type_score?: number | null;
    color_score?: number | null;
    feature_score?: number | null;
    temporal_score?: number | null;
    location_score?: number | null;
    contributing_signals: string[];
  };
  candidate_report?: {
    id: string;
    report_type: "lost" | "found";
    title: string;
    category: string;
    color: string;
    location: string;
    event_at: string;
    status: string;
  } | null;
  created_at: string;
}

export interface PaginatedMatchesResponse {
  items: MatchCandidatePublic[];
  total: number;
  page: number;
  page_size: number;
}

export function listReportMatches(
  reportType: "lost" | "found",
  reportId: string
): Promise<PaginatedMatchesResponse> {
  return requestJson<PaginatedMatchesResponse>(`/matching/${reportType}/${reportId}`);
}

export function runReportMatching(
  reportType: "lost" | "found",
  reportId: string
): Promise<PaginatedMatchesResponse> {
  return requestJson<PaginatedMatchesResponse>(`/matching/${reportType}/${reportId}/run`, {
    method: "POST",
  });
}

export interface ClaimPublic {
  id: string;
  match_id: string;
  lost_report_id: string | null;
  found_report_id: string | null;
  campus_id: string | null;
  status: string;
  evidence_summary?: Record<string, string | null> | null;
  additional_info_request?: string | null;
  additional_info_response?: string | null;
  review_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ClaimAdminView extends ClaimPublic {
  claimant_id: string;
  verification_result?: {
    completeness: string;
    consistency: string;
    overlap_ratio: number | null;
    summary: string;
  } | null;
  reviewed_by?: string | null;
}

export interface NotificationPublic {
  id: string;
  type: string;
  title: string;
  body: string;
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  is_read: boolean;
  created_at: string;
}

export function createClaim(payload: {
  match_id: string;
  evidence: {
    identifying_characteristics: string;
    distinguishing_marks?: string | null;
    purchase_or_origin_info?: string | null;
    additional_notes?: string | null;
  };
}): Promise<ClaimPublic> {
  return requestJson<ClaimPublic>("/claims", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMyClaims(): Promise<ClaimPublic[]> {
  return requestJson<ClaimPublic[]>("/claims");
}

export function submitClaimAdditionalInfo(claimId: string, response_text: string): Promise<ClaimPublic> {
  return requestJson<ClaimPublic>(`/claims/${claimId}/additional-information`, {
    method: "POST",
    body: JSON.stringify({ response_text }),
  });
}

export function withdrawClaim(claimId: string): Promise<ClaimPublic> {
  return requestJson<ClaimPublic>(`/claims/${claimId}/withdraw`, {
    method: "POST",
  });
}

export function adminListClaims(status?: string): Promise<ClaimAdminView[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return requestJson<ClaimAdminView[]>(`/admin/claims${qs}`);
}

export function adminReviewClaim(
  claimId: string,
  payload: {
    decision: "under_review" | "additional_information_required" | "approved" | "rejected";
    review_notes: string;
    additional_info_request?: string | null;
  }
): Promise<ClaimAdminView> {
  return requestJson<ClaimAdminView>(`/admin/claims/${claimId}/review`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listNotifications(): Promise<NotificationPublic[]> {
  return requestJson<NotificationPublic[]>("/notifications");
}

export function markNotificationRead(id: string): Promise<NotificationPublic> {
  return requestJson<NotificationPublic>(`/notifications/${id}/read`, {
    method: "PATCH",
  });
}

export interface RecoveryArrangementPublic {
  id: string;
  recovery_case_id: string;
  proposed_by: string;
  handover_point: string;
  scheduled_window: string;
  notes?: string | null;
  status: string;
  responded_by?: string | null;
  response_note?: string | null;
  created_at: string;
}

export interface HandoverConfirmationPublic {
  id: string;
  recovery_case_id: string;
  confirmed_by: string;
  participant_role: string;
  confirmation_note?: string | null;
  confirmed_at: string;
}

export interface RecoveryEventPublic {
  id: string;
  recovery_case_id: string;
  actor_id?: string | null;
  event_type: string;
  from_status?: string | null;
  to_status?: string | null;
  note?: string | null;
  created_at: string;
}

export interface RecoveryCasePublic {
  id: string;
  claim_id: string;
  lost_report_id: string;
  found_report_id: string;
  campus_id?: string | null;
  status: string;
  status_reason?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
  arrangements: RecoveryArrangementPublic[];
  confirmations: HandoverConfirmationPublic[];
  events: RecoveryEventPublic[];
}

export function createRecoveryCase(claim_id: string): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>("/recovery", {
    method: "POST",
    body: JSON.stringify({ claim_id }),
  });
}

export function listMyRecoveries(): Promise<RecoveryCasePublic[]> {
  return requestJson<RecoveryCasePublic[]>("/recovery");
}

export function getRecoveryCase(id: string): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${id}`);
}

export function proposeArrangement(
  recoveryId: string,
  payload: { handover_point: string; scheduled_window: string; notes?: string | null }
): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${recoveryId}/arrangements`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function respondArrangement(
  recoveryId: string,
  arrangementId: string,
  payload: { decision: "accepted" | "change_requested" | "declined"; response_note?: string | null }
): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${recoveryId}/arrangements/${arrangementId}/respond`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function confirmHandover(recoveryId: string, confirmation_note?: string | null): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${recoveryId}/confirm-handover`, {
    method: "POST",
    body: JSON.stringify({ confirmation_note: confirmation_note || null }),
  });
}

export function disputeRecovery(recoveryId: string, reason: string): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${recoveryId}/dispute`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export function adminListRecoveries(status?: string): Promise<RecoveryCasePublic[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return requestJson<RecoveryCasePublic[]>(`/admin/recovery${qs}`);
}

export function updateRecoveryStatus(
  recoveryId: string,
  payload: { status: string; reason?: string | null }
): Promise<RecoveryCasePublic> {
  return requestJson<RecoveryCasePublic>(`/recovery/${recoveryId}/status`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
