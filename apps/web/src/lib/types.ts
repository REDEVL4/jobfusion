export type AuthUser = {
  id: string;
  email: string;
  full_name: string | null;
  created_at: string;
};

export type TokenResponse = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: AuthUser;
};

export type JobSummary = {
  id: string;
  title: string;
  company_name: string;
  location_text: string | null;
  remote_type: string | null;
  employment_type: string | null;
  experience_level: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  source_primary: string;
  status: string;
  posted_at: string | null;
  canonical_url: string | null;
  apply_url: string | null;
  skills: string[];
  applicant_count: number | null;
  match_score: number | null;
  confidence_label: string | null;
  saved: boolean;
};

export type JobDetail = JobSummary & {
  description_raw: string | null;
  description_clean: string | null;
  apply_url: string | null;
  metadata_json: Record<string, unknown>;
};

export type JobSearchResponse = {
  items: JobSummary[];
  total: number;
  page: number;
  page_size: number;
  facets: Record<string, Record<string, number>>;
};

export type CandidateProfile = {
  id: string;
  user_id: string;
  headline: string | null;
  summary: string | null;
  target_titles: string[];
  preferred_locations: string[];
  remote_preference: string | null;
  salary_target_min: number | null;
  salary_target_max: number | null;
  style_profile: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type CandidateFact = {
  id: string;
  fact_type: string;
  subject: string | null;
  organization: string | null;
  start_date: string | null;
  end_date: string | null;
  value_text: string | null;
  value_json: Record<string, unknown>;
  confidence: number;
  created_at: string;
};

export type CandidateDocument = {
  id: string;
  doc_type: string;
  filename: string;
  label: string | null;
  mime_type: string;
  storage_key: string;
  parsed_text: string | null;
  is_active: boolean;
  created_at: string;
};

export type MatchResult = {
  overall_match: number;
  required_skill_coverage: number;
  preferred_skill_coverage: number;
  matched_evidence: Array<{ requirement: string; evidence: string }>;
  gaps: Array<{ requirement: string; gap_type: string }>;
  warnings: string[];
};

export type AsyncTask = {
  id: string;
  task_type: string;
  status: string;
  input_json: Record<string, unknown>;
  output_json: Record<string, unknown> | null;
  error_text: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
};

export type Application = {
  id: string;
  job_id: string;
  job_title: string | null;
  company_name: string | null;
  status: string;
  source_apply_mode: string;
  applied_at: string | null;
  reminder_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  documents: ApplicationDocument[];
};

export type ApplicationEvent = {
  id: string;
  application_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
};

export type ApplicationDocument = {
  id: string;
  application_id: string;
  doc_type: string;
  generation_id: string | null;
  storage_key: string;
  format: string;
  version_no: number;
  created_at: string;
};

export type AdminConnector = {
  id: string;
  slug: string;
  display_name: string;
  is_enabled: boolean;
  last_synced_at: string | null;
  config_json: Record<string, unknown>;
  connector_type: string;
  mode: string | null;
  docs_url: string | null;
  config_fields: Array<{ key: string; label: string; required: boolean; secret: boolean }>;
  job_count: number;
  last_run: {
    id: string;
    status: string;
    started_at: string;
    completed_at: string | null;
    upserted_count: number;
  } | null;
};

export type IngestionRun = {
  id: string;
  source_id: string | null;
  source_slug: string | null;
  source_name: string | null;
  status: string;
  fetched_count: number;
  upserted_count: number;
  error_count: number;
  message: string | null;
  started_at: string;
  completed_at: string | null;
};
