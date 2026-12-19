export type GoalType = "follower_growth" | "retention_depth" | "share_reach";
export type LanguageCode = "en" | "hi" | "hinglish";
export type ActivityType =
  | "research"
  | "scriptwriting"
  | "recording"
  | "editing"
  | "thumbnail_cover"
  | "publishing"
  | "other";

export const ACTIVITY_OPTIONS: { value: ActivityType; label: string }[] = [
  { value: "research", label: "Research" },
  { value: "scriptwriting", label: "Scriptwriting" },
  { value: "recording", label: "Recording" },
  { value: "editing", label: "Editing" },
  { value: "thumbnail_cover", label: "Thumbnail / Cover" },
  { value: "publishing", label: "Publishing" },
  { value: "other", label: "Other Production" },
];

export interface HealthResponse {
  status: "ok" | "degraded";
  database: "connected" | "unreachable";
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  whisper_available: boolean;
  ollama_available: boolean;
  free_disk_gb: number;
  feature_flags: {
    live_api_sync: boolean;
    forecasting: boolean;
  };
}

export interface CreatorProfile {
  id: string;
  display_name: string;
  primary_goal: GoalType;
  weekly_budget_hours: number;
  preferred_languages: LanguageCode[];
  is_demo_workspace: boolean;
  created_at: string;
  updated_at: string;
}

export interface EditVersion {
  id: string;
  project_id: string;
  version_number: number;
  parent_edit_id: string | null;
  notes: string | null;
  original_filename: string | null;
  media_storage_mode: "reference_readonly" | "managed_copy" | "metadata_only";
  file_sha256: string | null;
  file_size_bytes: number | null;
  media_format: string | null;
  video_codec: string | null;
  audio_codec: string | null;
  duration_ms: number | null;
  width_px: number | null;
  height_px: number | null;
  fps: number | null;
  logged_production_minutes: number;
  logged_production_hours: number;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  slug: string;
  content_group_id: string;
  title: string;
  topic_tag: string;
  primary_language: LanguageCode;
  description: string | null;
  is_demo: boolean;
  edit_count: number;
  imported_video_count: number;
  total_production_hours: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends Project {
  edits: EditVersion[];
}

export interface OverviewResponse {
  workspace: "personal" | "demo";
  total_projects: number;
  total_imported_videos: number;
  total_production_minutes: number;
  total_production_hours: number;
  weekly_budget_hours: number | null;
  recent_projects: Project[];
  recent_activity: {
    kind: string;
    summary: string;
    project_id: string | null;
    occurred_at: string;
  }[];
}

export interface TimeLog {
  id: string;
  edit_version_id: string;
  activity_type: ActivityType;
  duration_minutes: number;
  notes: string | null;
  logged_at: string;
  created_at: string;
  updated_at: string;
}

export interface MediaIngestResponse {
  edit_version: EditVersion;
  duplicate_detected: boolean;
  matching_edit_ids: string[];
}

export type JobStatus =
  | "queued"
  | "running"
  | "succeeded"
  | "failed_retryable"
  | "failed_terminal"
  | "cancelled";

export type ObservationType =
  | "pause"
  | "loudness_integrated"
  | "loudness_range"
  | "loudness_momentary"
  | "loudness_shortterm"
  | "loudness_dip"
  | "sample_peak"
  | "true_peak"
  | "true_peak_clipping"
  | "black_frame"
  | "scene_cut"
  | "audio_unavailable";

export interface TechnicalAnalysisConfig {
  silence_threshold_db?: number;
  silence_min_duration_sec?: number;
  black_min_duration_sec?: number;
  black_pic_th?: number;
  black_pix_th?: number;
  scene_threshold?: number;
  audio_stream_index?: number;
  true_peak_review_threshold_dbtp?: number;
}

export interface AnalysisSummaryPayload {
  media?: {
    format_name?: string;
    duration_ms?: number | null;
    has_video?: boolean;
    video_codec?: string | null;
    width_px?: number | null;
    height_px?: number | null;
    fps?: number | null;
    is_vfr?: boolean;
    rotation_deg?: number;
    orientation?: string | null;
    audio_present?: boolean;
    audio_stream_count?: number;
    selected_audio_index?: number | null;
    selected_audio_codec?: string | null;
  };
  silence?: {
    audio_stream_index?: number | null;
    silence_count?: number;
    detected_silence_ms?: number | null;
    detected_silence_pct?: number | null;
    entirely_silent?: boolean | null;
    unavailable_reason?: string | null;
  };
  loudness?: {
    audio_stream_index?: number | null;
    integrated_lufs?: number | null;
    loudness_range_lu?: number | null;
    momentary_max_lufs?: number | null;
    short_term_max_lufs?: number | null;
    sample_peak_dbfs?: number | null;
    true_peak_dbtp?: number | null;
    measurement_status?: string;
    unavailable_reason?: string | null;
  };
  black_frames?: {
    black_count?: number;
    detected_black_ms?: number | null;
    entirely_black?: boolean | null;
    unavailable_reason?: string | null;
  };
  scenes?: {
    scene_transition_count?: number | null;
    estimated_shot_count?: number | null;
    estimated_avg_shot_ms?: number | null;
    median_shot_ms?: number | null;
    longest_shot_ms?: number | null;
    unavailable_reason?: string | null;
  };
  integrity?: {
    input_sha256_before?: string;
    input_sha256_after?: string;
    sha256_unchanged?: boolean;
  };
  runtime?: {
    peak_rss_mb?: number | null;
    temp_bytes_peak?: number;
  };
}

export interface AnalysisJob {
  id: string;
  edit_version_id: string;
  job_type: "technical" | "transcribe" | "hook" | "embed";
  status: JobStatus;
  input_hash: string | null;
  attempt: number;
  max_attempts: number;
  progress_pct: number | null;
  progress_stage: string | null;
  cancel_requested: boolean;
  worker_id: string | null;
  config_json: TechnicalAnalysisConfig | null;
  detector_versions_json: Record<string, string> | null;
  summary_json: AnalysisSummaryPayload | null;
  execution_duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
  deduplicated?: boolean;
}

export interface JobProgress {
  job_id: string;
  edit_version_id: string;
  status: JobStatus;
  progress_pct: number | null;
  progress_stage: string | null;
  cancel_requested: boolean;
  attempt: number;
  max_attempts: number;
  execution_duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  heartbeat_at: string | null;
  updated_at: string;
}

export interface TechnicalObservation {
  id: string;
  edit_version_id: string;
  job_id: string;
  obs_type: ObservationType;
  start_ms: number;
  end_ms: number;
  duration_ms: number | null;
  metric_value: number | null;
  unit: string | null;
  threshold_value: number | null;
  severity: "info" | "warning" | "high";
  detector_source: string;
  detector_version: string | null;
  explanation: string | null;
  suggested_action: string | null;
  details_json: Record<string, unknown> | null;
  created_at: string;
}

export interface ObservationsResponse {
  edit_version_id: string;
  analysis_job_id: string | null;
  analysis_status: string;
  items: TechnicalObservation[];
  total: number;
  limit: number;
  offset: number;
  counts_by_type: Record<string, number>;
}

export interface AnalysisSummaryResponse {
  edit_version_id: string;
  overall_state: "no_analysis" | "queued" | "processing" | "completed" | "cancelled" | "failed";
  latest_job: AnalysisJob | null;
  completed_job: AnalysisJob | null;
  summary: AnalysisSummaryPayload | null;
  observation_count: number;
  counts_by_type: Record<string, number>;
}

export interface DeletePreviewResponse {
  project_id: string;
  slug: string;
  dry_run: boolean;
  deleted: boolean;
  impact: {
    edit_versions: number;
    time_logs: number;
    observations: number;
    publications: number;
    metric_snapshots: number;
    derived_cache_bytes: number;
  };
}

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let code = "HTTP_ERROR";
    let msg = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      if (payload?.error?.code) code = payload.error.code;
      if (payload?.error?.message) msg = payload.error.message;
    } catch {
      // ignore non-json body
    }
    throw new ApiError(res.status, code, msg);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>("/health"),
  getOverview: (workspace: "personal" | "demo" = "personal") =>
    request<OverviewResponse>(`/overview?workspace=${workspace}`),
  getProfile: () => request<CreatorProfile>("/profile"),
  updateProfile: (data: {
    display_name: string;
    primary_goal: GoalType;
    weekly_budget_hours: number;
    preferred_languages: LanguageCode[];
  }) => request<CreatorProfile>("/profile", { method: "PUT", body: JSON.stringify(data) }),

  listProjects: (workspace: "personal" | "demo" = "personal") =>
    request<{ items: Project[]; total: number }>(`/projects?workspace=${workspace}&limit=100`),
  createProject: (data: {
    title: string;
    topic_tag: string;
    primary_language: LanguageCode;
    description?: string | null;
    is_demo?: boolean;
  }) => request<Project>("/projects", { method: "POST", body: JSON.stringify(data) }),
  getProject: (id: string) => request<ProjectDetail>(`/projects/${id}`),
  updateProject: (
    id: string,
    data: {
      title?: string;
      topic_tag?: string;
      primary_language?: LanguageCode;
      description?: string | null;
    },
  ) => request<Project>(`/projects/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  previewDeleteProject: (id: string) =>
    request<DeletePreviewResponse>(`/projects/${id}?dry_run=true`, { method: "DELETE" }),
  deleteProject: (id: string, slug: string) =>
    request<DeletePreviewResponse>(`/projects/${id}`, {
      method: "DELETE",
      headers: { "X-Confirm-Delete": `DELETE ${slug}` },
    }),

  createEdit: (projectId: string, data: { parent_edit_id?: string | null; notes?: string | null }) =>
    request<EditVersion>(`/projects/${projectId}/edits`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  getEdit: (editId: string) => request<EditVersion>(`/edits/${editId}`),

  ingestMediaPath: (
    editId: string,
    data: {
      local_path: string;
      media_storage_mode: "reference_readonly" | "managed_copy";
      allow_duplicate?: boolean;
    },
  ) => request<MediaIngestResponse>(`/edits/${editId}/media`, { method: "POST", body: JSON.stringify(data) }),

  uploadMediaFile: (editId: string, file: File, allowDuplicate = false) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("allow_duplicate", String(allowDuplicate));
    return request<MediaIngestResponse>(`/edits/${editId}/media/upload`, {
      method: "POST",
      body: fd,
    });
  },

  mediaStreamUrl: (editId: string) => `${API_BASE}/edits/${editId}/media/stream`,

  listTimeLogs: (editId: string) => request<TimeLog[]>(`/edits/${editId}/time-logs`),
  createTimeLog: (
    editId: string,
    data: { activity_type: ActivityType; duration_minutes: number; notes?: string | null },
  ) => request<TimeLog>(`/edits/${editId}/time-logs`, { method: "POST", body: JSON.stringify(data) }),
  updateTimeLog: (
    logId: string,
    data: { activity_type?: ActivityType; duration_minutes?: number; notes?: string | null },
  ) => request<TimeLog>(`/time-logs/${logId}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteTimeLog: (logId: string) =>
    request<{ deleted: boolean; logged_production_minutes: number; logged_production_hours: number }>(
      `/time-logs/${logId}`,
      { method: "DELETE" },
    ),

  startTechnicalAnalysis: (
    editId: string,
    config?: TechnicalAnalysisConfig,
    idempotencyKey?: string,
  ) =>
    request<AnalysisJob>(`/edits/${editId}/jobs/technical`, {
      method: "POST",
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      body: JSON.stringify(config ? { config } : {}),
    }),

  listEditJobs: (editId: string, limit = 20, offset = 0) =>
    request<{ edit_version_id: string; items: AnalysisJob[]; total: number; limit: number; offset: number }>(
      `/edits/${editId}/jobs?limit=${limit}&offset=${offset}`,
    ),

  getJob: (jobId: string) => request<AnalysisJob>(`/jobs/${jobId}`),
  getJobProgress: (jobId: string) => request<JobProgress>(`/jobs/${jobId}/progress`),
  cancelJob: (jobId: string) => request<AnalysisJob>(`/jobs/${jobId}/cancel`, { method: "POST" }),
  retryJob: (jobId: string) => request<AnalysisJob>(`/jobs/${jobId}/retry`, { method: "POST" }),

  getEditObservations: (
    editId: string,
    params?: { obs_type?: string; severity?: string; limit?: number; offset?: number },
  ) => {
    const qs = new URLSearchParams();
    if (params?.obs_type) qs.set("obs_type", params.obs_type);
    if (params?.severity) qs.set("severity", params.severity);
    qs.set("limit", String(params?.limit ?? 200));
    qs.set("offset", String(params?.offset ?? 0));
    return request<ObservationsResponse>(`/edits/${editId}/observations?${qs.toString()}`);
  },

  getEditAnalysisSummary: (editId: string) =>
    request<AnalysisSummaryResponse>(`/edits/${editId}/analysis-summary`),
};
