export type SeverityLevel = "Critical" | "High" | "Medium" | "Low" | "Info";

export type ScanStatus = "queued" | "processing" | "completed" | "failed" | "partial";

export type ScanType = "sandbox" | "github_pr";

export type SupportedLanguage = "python" | "javascript" | "typescript" | "java" | "php";

export type ReviewMode = "balanced" | "strict_security" | "performance" | "clean_code";

export type AIProviderName =
  | "gemini"
  | "anthropic"
  | "groq"
  | "openai"
  | "mistral"
  | "openrouter";

export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T | null;
}

export interface ApiError {
  success: false;
  message: string;
  error_code: string;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface UserProfile {
  id: string;
  email: string | null;
  full_name: string | null;
  avatar_url: string | null;
  role: "user" | "admin";
  onboarding_completed: boolean;
  review_mode: ReviewMode;
  created_at: string;
}

export interface VerifyKeyResponse {
  valid: boolean;
  provider: AIProviderName;
  model: string;
  latency_ms: number;
}

export interface ConfiguredProviderOut {
  provider: AIProviderName;
  display_name: string;
  key_status: "active" | "invalid" | "revoked" | "not_configured";
  key_hint: string | null;
  is_active: boolean;
  last_verified_at: string | null;
  model: string;
}

export interface AIStatusResponse {
  configured: boolean;
  provider: AIProviderName;
  active_provider: AIProviderName | null;
  configured_providers: ConfiguredProviderOut[];
  key_status: "active" | "invalid" | "revoked" | "not_configured";
  key_hint: string | null;
  last_verified_at: string | null;
  model: string;
  latency_ms: number | null;
}

export interface SecurityFinding {
  id: string;
  category: string;
  severity: SeverityLevel;
  title: string;
  file_path: string;
  line_start: number | null;
  line_end: number | null;
  description: string;
  evidence: string;
  recommendation: string;
  suggested_fix_code: string | null;
  confidence: number;
  fingerprint: string;
  github_comment_id: number | null;
  dismissed: boolean;
  dismissed_at: string | null;
  created_at: string;
}

export interface ScanResult {
  id: string;
  repository_id: string | null;
  repository_name: string | null;
  scan_type: ScanType;
  language: string | null;
  pr_number: number | null;
  pr_title: string | null;
  head_sha: string | null;
  scan_status: ScanStatus;
  provider: string;
  model_used: string | null;
  summary: string | null;
  error_code: string | null;
  error_message: string | null;
  total_findings: number;
  highest_severity: SeverityLevel | null;
  processing_duration_ms: number | null;
  tokens_saved: number;
  tokens_used: number;
  review_posted: boolean;
  review_url: string | null;
  created_at: string;
  completed_at: string | null;
  findings: SecurityFinding[];
}

export interface GitHubInstallation {
  id: string;
  github_installation_id: number;
  account_login: string;
  account_type: string;
  installation_status: string;
  created_at: string;
}

export interface Repository {
  id: string;
  installation_id: string;
  github_repo_id: number;
  full_name: string;
  default_branch: string | null;
  visibility: string;
  monitoring_enabled: boolean;
  total_prs_scanned: number;
  last_scanned_at: string | null;
  created_at: string;
}

export interface OverviewKPIs {
  total_prs_scanned: number;
  total_pr_scan_runs: number;
  total_sandbox_scans: number;
  total_vulnerabilities: number;
  critical_vulnerabilities: number;
  repositories_connected: number;
  total_repositories: number;
  avg_scan_latency_ms: number | null;
  total_tokens_saved: number;
  total_tokens_used: number;
  dismissed_findings: number;
  precision_rate: number | null;
  active_provider: string | null;
  gemini_configured: boolean;
  ai_configured: boolean;
  github_connected: boolean;
}

export interface ProviderPerformanceItem {
  provider: string;
  total_reviews: number;
  avg_latency_ms: number | null;
  total_tokens_used: number;
  total_findings: number;
  dismissed_findings: number;
}

export interface AnalyticsResponse {
  severity_distribution: { severity: string; count: number }[];
  weekly_activity: { week_start: string; pr_scans: number; sandbox_scans: number }[];
  vulnerabilities_over_time: {
    date: string;
    critical: number;
    high: number;
    medium: number;
    low: number;
    info: number;
  }[];
  repository_comparison: {
    repository_id: string;
    repository_name: string;
    total_scans: number;
    total_findings: number;
    critical_count: number;
  }[];
  category_distribution: { category: string; count: number }[];
  provider_performance: ProviderPerformanceItem[];
}

export interface RecentActivityItem {
  scan_id: string;
  scan_type: ScanType;
  repository_name: string | null;
  language: string | null;
  pr_number: number | null;
  pr_title: string | null;
  scan_status: ScanStatus;
  provider: string;
  model_used: string | null;
  total_findings: number;
  tokens_saved: number;
  tokens_used: number;
  processing_duration_ms: number | null;
  highest_severity: SeverityLevel | null;
  finding_categories: string[];
  review_url: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  event_type: string;
  description: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AdminMetrics {
  total_users: number;
  active_users_30d: number;
  total_completed_scans: number;
  total_pr_scans: number;
  total_sandbox_scans: number;
  total_findings: number;
  failed_scans: number;
  avg_latency_ms: number | null;
}

export interface AdminWebhookEvent {
  id: string;
  delivery_id: string;
  github_installation_id: number | null;
  github_repo_id: number | null;
  event_type: string;
  action: string | null;
  processing_status: string;
  error_message: string | null;
  received_at: string;
  processed_at: string | null;
}

export interface AdminHealth {
  status: string;
  db_latency_ms: number;
  pending_jobs: number;
  stale_jobs: number;
}
