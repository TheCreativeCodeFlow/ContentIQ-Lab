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

export type JobType = "technical" | "transcribe" | "hook" | "embed";
export type WhisperLanguageMode = "auto" | "en" | "hi";
export type WhisperModelName = "tiny" | "base" | "small";
export type DetectedScript = "latin" | "devanagari" | "mixed" | "unknown";

export interface TranscribeJobConfig {
  language_mode?: WhisperLanguageMode;
  model_name?: WhisperModelName;
  audio_stream_index?: number;
  domain_prompt?: string | null;
}

export interface TranscriptSegment {
  id: string;
  transcript_id: string;
  segment_index: number;
  start_ms: number;
  end_ms: number;
  raw_asr_text: string;
  edited_text: string;
  detected_script: DetectedScript;
  is_human_verified: boolean;
  revision_number: number;
  updated_at: string;
}

export interface TranscriptRevision {
  id: string;
  transcript_id: string;
  revision_number: number;
  source: "asr_initial" | "manual_edit" | "restore" | "mark_reviewed";
  note: string | null;
  word_count: number;
  segments_snapshot_json: Array<Record<string, unknown>>;
  created_at: string;
}

export interface TranscriptResponse {
  id: string;
  edit_version_id: string;
  job_id: string | null;
  is_current: boolean;
  language_mode: string;
  detected_language: string | null;
  asr_engine: string;
  model_name: string;
  model_version: string | null;
  inference_config_json: Record<string, unknown> | null;
  current_revision: number;
  word_count: number;
  needs_human_review: boolean;
  review_status: "needs_review" | "reviewed" | "outdated";
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  speech_analytics_outdated: boolean;
  hooks_outdated: boolean;
  segments: TranscriptSegment[];
}

export interface SpeechMetricEntry {
  label: string;
  value: number | null;
  unit: string;
  available: boolean;
  formula: string;
  inputs: Record<string, unknown>;
  limitations: string;
  timestamp_ms?: number | null;
  segment_id?: string | null;
  text?: string | null;
  items?: Array<Record<string, unknown>>;
  pause_count?: number;
  technical_silence_ms?: number;
  inter_segment_gap_ms?: number;
  merged_non_overlapping_pause_ms?: number;
  longest_pause_ms?: number;
  initial_silence_ms?: number | null;
}

export interface SpeechAnalyticsResponse {
  id: string;
  edit_version_id: string;
  transcript_id: string;
  transcript_revision: number;
  is_outdated: boolean;
  metrics: {
    word_count: SpeechMetricEntry;
    overall_wpm: SpeechMetricEntry;
    active_wpm: SpeechMetricEntry;
    first_speech: SpeechMetricEntry;
    filler_summary: SpeechMetricEntry;
    repetition_summary: SpeechMetricEntry;
    pause_summary: SpeechMetricEntry;
  };
  created_at: string;
  updated_at: string;
}

export interface HookSuggestion {
  id?: string | null;
  rank_order: number;
  suggested_hook_text: string;
  mechanism_reason: string;
  evidence_refs: {
    observed_behaviour?: string;
    timestamp_ms?: number;
    supporting_text?: string | null;
    supporting_segment_ids?: string[];
    rule_used?: string;
    evidence_limitation?: string;
  };
}

export interface HookAnalysisResponse {
  id: string;
  edit_version_id: string;
  transcript_id: string | null;
  transcript_revision: number | null;
  is_outdated: boolean;
  window_start_ms: number;
  window_end_ms: number;
  hook_label: string;
  categories: string[];
  opening_text: string | null;
  initial_silence_ms: number | null;
  opening_cuts_count: number;
  has_timing_uncertainty: boolean;
  rationale: string;
  categories_json: {
    supported_categories?: string[];
    primary_categories?: string[];
    windows?: Record<
      string,
      {
        window_start_ms: number;
        window_end_ms: number;
        segment_ids: string[];
        segment_indices: number[];
        text: string;
        word_count: number;
        categories: string[];
        rules: Array<{ category: string; rule: string; detail: string }>;
        crosses_boundary: boolean;
        timing_uncertainty_note: string | null;
        scene_cuts_count: number;
      }
    >;
    first_speech_ms?: number | null;
    has_greeting_prefix?: boolean;
    greeting_phrase?: string | null;
    has_numerical_opening?: boolean;
    repeated_opening_phrase?: string | null;
    technical_inputs?: {
      initial_silence_ms: number | null;
      cuts_3s: number;
      cuts_5s: number;
      cuts_10s: number;
    };
  };
  suggestions: HookSuggestion[];
  created_at: string;
  updated_at: string;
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

  listEditJobs: (editId: string, limit = 20, offset = 0, jobType?: JobType) => {
    const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (jobType) qs.set("job_type", jobType);
    return request<{ edit_version_id: string; items: AnalysisJob[]; total: number; limit: number; offset: number }>(
      `/edits/${editId}/jobs?${qs.toString()}`,
    );
  },

  startTranscription: (
    editId: string,
    config?: TranscribeJobConfig,
    idempotencyKey?: string,
  ) =>
    request<AnalysisJob>(`/edits/${editId}/jobs/transcribe`, {
      method: "POST",
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      body: JSON.stringify(config ?? {}),
    }),

  getTranscript: (editId: string) => request<TranscriptResponse>(`/edits/${editId}/transcript`),

  searchTranscriptSegments: (editId: string, q?: string, limit = 200, offset = 0) => {
    const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (q && q.trim()) qs.set("q", q.trim());
    return request<{
      transcript_id: string;
      edit_version_id: string;
      items: TranscriptSegment[];
      total: number;
      limit: number;
      offset: number;
    }>(`/edits/${editId}/transcript/segments?${qs.toString()}`);
  },

  updateTranscriptSegment: (
    segmentId: string,
    data: { edited_text: string; is_human_verified?: boolean; expected_revision?: number; note?: string | null },
  ) =>
    request<TranscriptResponse>(`/transcript-segments/${segmentId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  listTranscriptRevisions: (editId: string) =>
    request<TranscriptRevision[]>(`/edits/${editId}/transcript/revisions`),

  restoreTranscriptRevision: (editId: string, revisionNumber: number, note?: string | null) =>
    request<TranscriptResponse>(`/edits/${editId}/transcript/revisions/${revisionNumber}/restore`, {
      method: "POST",
      body: JSON.stringify({ note: note ?? null }),
    }),

  markTranscriptReviewed: (editId: string, verifyAllSegments = true) =>
    request<TranscriptResponse>(`/edits/${editId}/transcript/review`, {
      method: "POST",
      body: JSON.stringify({ verify_all_segments: verifyAllSegments }),
    }),

  exportTranscriptUrl: (editId: string, format: "txt" | "srt" | "vtt", raw = false) =>
    `${API_BASE}/edits/${editId}/transcript/export?format=${format}&raw=${raw ? "true" : "false"}`,

  fetchTranscriptExport: async (editId: string, format: "txt" | "srt" | "vtt", raw = false) => {
    const res = await fetch(
      `${API_BASE}/edits/${editId}/transcript/export?format=${format}&raw=${raw ? "true" : "false"}`,
    );
    if (!res.ok) {
      throw new ApiError(res.status, "EXPORT_FAILED", `Failed to export ${format.toUpperCase()}.`);
    }
    return res.text();
  },

  getSpeechAnalytics: (editId: string) =>
    request<SpeechAnalyticsResponse>(`/edits/${editId}/speech-analytics`),

  computeSpeechAnalytics: (editId: string, customFillers?: string[]) =>
    request<SpeechAnalyticsResponse>(`/edits/${editId}/speech-analytics`, {
      method: "POST",
      body: JSON.stringify(customFillers ? { custom_fillers: customFillers } : {}),
    }),

  getHookAnalysis: (editId: string) => request<HookAnalysisResponse>(`/edits/${editId}/hooks`),

  analyzeHooks: (editId: string) =>
    request<HookAnalysisResponse>(`/edits/${editId}/hooks/analyze`, { method: "POST" }),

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

  // Sprint 4: Publications, immutable metric snapshots, CSV import, and KPIs
  listPublications: (params?: {
    workspace?: "personal" | "demo";
    edit_version_id?: string;
    platform?: "all" | PlatformType;
    status?: "active" | "archived" | "all";
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.workspace) qs.set("workspace", params.workspace);
    if (params?.edit_version_id) qs.set("edit_version_id", params.edit_version_id);
    if (params?.platform) qs.set("platform", params.platform);
    if (params?.status) qs.set("status", params.status);
    qs.set("limit", String(params?.limit ?? 100));
    qs.set("offset", String(params?.offset ?? 0));
    return request<Publication[]>(`/publications?${qs.toString()}`);
  },

  createPublication: (data: {
    edit_version_id: string;
    platform: PlatformType;
    account_label?: string;
    external_post_id?: string | null;
    manual_identity_key?: string | null;
    permalink?: string | null;
    published_at: string;
    published_timezone?: string;
    packaging_minutes?: number;
    metric_regime?: string;
    notes?: string | null;
  }) =>
    request<Publication>("/publications", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getPublication: (pubId: string) => request<PublicationDetail>(`/publications/${pubId}`),

  updatePublication: (
    pubId: string,
    data: {
      account_label?: string;
      external_post_id?: string | null;
      permalink?: string | null;
      published_at?: string;
      published_timezone?: string;
      status?: PublicationStatus;
      packaging_minutes?: number;
      metric_regime?: string;
      notes?: string | null;
      change_reason?: string | null;
    },
  ) =>
    request<Publication>(`/publications/${pubId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  ingestSnapshot: (
    pubId: string,
    data: {
      captured_at: string;
      post_age_hours: number;
      age_bucket_hours: number;
      source?: RecordSource;
      correction_reason?: string | null;
      views?: number | null;
      likes?: number | null;
      comments?: number | null;
      shares?: number | null;
      attributed_followers_gained?: number | null;
      avg_watch_duration_sec?: number | null;
      ig_reach?: number | null;
      ig_saved?: number | null;
      ig_reels_skip_rate?: number | null;
      yt_engaged_views?: number | null;
      yt_stayed_to_watch_pct?: number | null;
    },
  ) =>
    request<SnapshotIngestResult>(`/publications/${pubId}/snapshots`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  csvTemplateUrl: () => `${API_BASE}/imports/csv/template`,

  validateCsvImport: async (params: {
    source_format: CsvSourceFormat;
    file?: File | null;
    csv_text?: string;
    column_mapping?: Record<string, string>;
  }) => {
    const form = new FormData();
    form.append("source_format", params.source_format);
    if (params.file) {
      form.append("file", params.file);
    } else if (params.csv_text !== undefined) {
      form.append("csv_text", params.csv_text);
    }
    if (params.column_mapping && Object.keys(params.column_mapping).length > 0) {
      form.append("column_mapping", JSON.stringify(params.column_mapping));
    }
    return request<CsvValidationResponse>("/imports/csv/validate", {
      method: "POST",
      body: form,
    });
  },

  commitCsvImport: (
    data: {
      validation_token: string;
      expected_file_sha256?: string | null;
      expected_mapping_sha256?: string | null;
    },
    idempotencyKey?: string,
  ) =>
    request<CsvCommitResponse>("/imports/csv/commit", {
      method: "POST",
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      body: JSON.stringify(data),
    }),

  cancelCsvPreview: (validationToken: string) =>
    request<{ cancelled: boolean; validation_token: string }>(
      `/imports/csv/preview/${encodeURIComponent(validationToken)}`,
      { method: "DELETE" },
    ),

  listImportBatches: () => request<ImportBatchSummary[]>("/imports"),

  getAnalyticsSummary: (params?: {
    workspace?: "personal" | "demo";
    platform?: "all" | PlatformType;
    age_bucket_hours?: number;
    tolerance_hours?: number;
    date_from?: string;
    date_to?: string;
  }) => {
    const qs = new URLSearchParams();
    qs.set("workspace", params?.workspace ?? "personal");
    qs.set("platform", params?.platform ?? "all");
    qs.set("age_bucket_hours", String(params?.age_bucket_hours ?? 48));
    qs.set("tolerance_hours", String(params?.tolerance_hours ?? 12));
    if (params?.date_from) qs.set("date_from", params.date_from);
    if (params?.date_to) qs.set("date_to", params.date_to);
    return request<AnalyticsSummaryResponse>(`/analytics/summary?${qs.toString()}`);
  },

  // Sprint 5: Cohort Comparisons, Recommendations, Experiment Lab, Weekly Planner & Reports
  listCohortComparisons: (workspace: "personal" | "demo" = "personal", limit = 30, offset = 0) =>
    request<{ items: ComparisonRun[]; total: number; limit: number; offset: number }>(
      `/comparisons/cohort?workspace=${workspace}&limit=${limit}&offset=${offset}`,
    ),

  runCohortComparison: (data: CohortComparisonRequest) =>
    request<ComparisonRun>("/comparisons/cohort", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getCohortComparison: (comparisonId: string) =>
    request<ComparisonRun>(`/comparisons/cohort/${comparisonId}`),

  listRecommendations: (
    workspace: "personal" | "demo" = "personal",
    decisionStatus?: string,
    limit = 50,
    offset = 0,
  ) => {
    const qs = new URLSearchParams({
      workspace,
      limit: String(limit),
      offset: String(offset),
    });
    if (decisionStatus) qs.set("decision_status", decisionStatus);
    return request<{ items: Recommendation[]; total: number; limit: number; offset: number }>(
      `/recommendations?${qs.toString()}`,
    );
  },

  generateRecommendation: (data: {
    workspace: "personal" | "demo";
    comparison_run_id: string;
    edit_version_id?: string | null;
    publication_id?: string | null;
  }) =>
    request<Recommendation>("/recommendations/generate", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  recordRecommendationDecision: (
    recommendationId: string,
    data: { decision_status: "accepted" | "modified" | "rejected" | "deferred"; decision_notes?: string | null },
  ) =>
    request<Recommendation>(`/recommendations/${recommendationId}/decision`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listExperiments: (workspace: "personal" | "demo" = "personal", status?: string, limit = 50, offset = 0) => {
    const qs = new URLSearchParams({
      workspace,
      limit: String(limit),
      offset: String(offset),
    });
    if (status) qs.set("status", status);
    return request<{ items: Experiment[]; total: number; limit: number; offset: number }>(
      `/experiments?${qs.toString()}`,
    );
  },

  createExperiment: (data: ExperimentCreateRequest) =>
    request<Experiment>("/experiments", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateExperiment: (
    experimentId: string,
    data: {
      title?: string;
      hypothesis_statement?: string;
      intended_change?: string;
      revised_edit_id?: string | null;
      actual_changes_made?: string | null;
      linked_publication_ids?: string[] | null;
      deviations_note?: string | null;
      suggestion_implemented?: boolean | null;
    },
  ) =>
    request<Experiment>(`/experiments/${experimentId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  launchExperiment: (experimentId: string) =>
    request<Experiment>(`/experiments/${experimentId}/launch`, { method: "POST" }),

  cancelExperiment: (experimentId: string) =>
    request<Experiment>(`/experiments/${experimentId}/cancel`, { method: "POST" }),

  evaluateExperiment: (
    experimentId: string,
    data?: { override_verdict?: VerdictType | null; evaluator_note?: string | null },
  ) =>
    request<ExperimentOutcome>(`/experiments/${experimentId}/evaluate`, {
      method: "POST",
      body: JSON.stringify(data ?? {}),
    }),

  getWeeklyPlan: (weekStartDate: string, workspace: "personal" | "demo" = "personal", timezone = "UTC") =>
    request<WeeklyPlanResponse>(
      `/planner/tasks?week_start_date=${encodeURIComponent(weekStartDate)}&workspace=${workspace}&timezone=${encodeURIComponent(timezone)}`,
    ),

  updateWeeklyPlan: (data: {
    workspace: "personal" | "demo";
    week_start_date: string;
    timezone: string;
    budget_minutes: number;
    notes?: string | null;
  }) =>
    request<WeeklyPlanResponse>("/planner/plan", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  createPlannedTask: (data: {
    workspace: "personal" | "demo";
    week_start_date: string;
    timezone: string;
    task_type: TaskType;
    title: string;
    scheduled_date?: string | null;
    priority?: number;
    estimated_minutes: number;
    actual_minutes?: number | null;
    status?: "scheduled" | "unscheduled" | "in_progress" | "completed";
    project_id?: string | null;
    edit_version_id?: string | null;
    experiment_id?: string | null;
    publication_id?: string | null;
    notes?: string | null;
  }) =>
    request<WeeklyPlanResponse>("/planner/tasks", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updatePlannedTask: (
    taskId: string,
    data: {
      title?: string;
      task_type?: TaskType;
      scheduled_date?: string | null;
      clear_scheduled_date?: boolean;
      priority?: number;
      estimated_minutes?: number;
      actual_minutes?: number | null;
      status?: TaskStatus;
      notes?: string | null;
    },
  ) =>
    request<WeeklyPlanResponse>(`/planner/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deletePlannedTask: (taskId: string) =>
    request<WeeklyPlanResponse>(`/planner/tasks/${taskId}`, { method: "DELETE" }),

  carryOverPlannedTask: (
    taskId: string,
    data: { target_week_start_date: string; target_scheduled_date?: string | null; target_timezone?: string | null },
  ) =>
    request<WeeklyPlanResponse>(`/planner/tasks/${taskId}/carry-over`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getProjectReportJson: (projectId: string, includeInternalPaths = false) =>
    request<PortableProjectReport>(
      `/reports/projects/${projectId}?format=json&include_internal_paths=${includeInternalPaths ? "true" : "false"}`,
    ),

  getProjectReportMarkdown: async (projectId: string, includeInternalPaths = false) => {
    const res = await fetch(
      `${API_BASE}/reports/projects/${projectId}?format=markdown&include_internal_paths=${includeInternalPaths ? "true" : "false"}`,
    );
    if (!res.ok) throw new ApiError(res.status, "REPORT_FAILED", "Failed to export Markdown report.");
    return res.text();
  },

  getWeeklyReportJson: (
    weekStartDate: string,
    workspace: "personal" | "demo" = "personal",
    timezone = "UTC",
    includeInternalPaths = false,
  ) =>
    request<PortableWeeklyReport>(
      `/reports/weekly?week_start_date=${encodeURIComponent(weekStartDate)}&workspace=${workspace}&timezone=${encodeURIComponent(timezone)}&format=json&include_internal_paths=${includeInternalPaths ? "true" : "false"}`,
    ),

  getWeeklyReportMarkdown: async (
    weekStartDate: string,
    workspace: "personal" | "demo" = "personal",
    timezone = "UTC",
    includeInternalPaths = false,
  ) => {
    const res = await fetch(
      `${API_BASE}/reports/weekly?week_start_date=${encodeURIComponent(weekStartDate)}&workspace=${workspace}&timezone=${encodeURIComponent(timezone)}&format=markdown&include_internal_paths=${includeInternalPaths ? "true" : "false"}`,
    );
    if (!res.ok) throw new ApiError(res.status, "REPORT_FAILED", "Failed to export Weekly Markdown report.");
    return res.text();
  },
};

export type PlatformType = "instagram_reels" | "youtube_shorts";
export type PublicationFormat = "reel" | "short";
export type RecordSource = "manual" | "csv_import" | "api_sync";
export type PublicationStatus = "active" | "archived";
export type CsvSourceFormat =
  | "canonical_csv"
  | "generic_csv"
  | "youtube_studio_csv"
  | "meta_business_csv";

export interface PublicationRevision {
  id: string;
  publication_id: string;
  revision_number: number;
  change_reason: string | null;
  snapshot_json: Record<string, unknown>;
  created_at: string;
}

export interface MetricSnapshot {
  id: string;
  publication_id: string;
  import_batch_id: string | null;
  revision_number: number;
  captured_at: string;
  imported_at: string;
  source: RecordSource;
  metric_regime: string;
  post_age_hours: number;
  age_bucket_hours: number;
  units_json: Record<string, string> | null;
  correction_reason: string | null;
  row_payload_hash: string;
  is_active: boolean;
  supersedes_snapshot_id: string | null;
  views: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  attributed_followers_gained: number | null;
  avg_watch_duration_sec: number | null;
  ig_reach: number | null;
  ig_saved: number | null;
  ig_reels_skip_rate: number | null;
  yt_engaged_views: number | null;
  yt_stayed_to_watch_pct: number | null;
  created_at: string;
}

export interface Publication {
  id: string;
  edit_version_id: string;
  project_id: string;
  project_title: string;
  edit_version_number: number;
  platform: PlatformType;
  account_label: string;
  external_post_id: string | null;
  manual_identity_key: string;
  permalink: string | null;
  published_at: string;
  published_timezone: string;
  format_type: PublicationFormat;
  source: RecordSource;
  status: PublicationStatus;
  packaging_minutes: number;
  metric_regime: string;
  notes: string | null;
  is_demo: boolean;
  latest_active_snapshot: MetricSnapshot | null;
  snapshot_count: number;
  created_at: string;
  updated_at: string;
}

export interface PublicationDetail extends Publication {
  revisions: PublicationRevision[];
  snapshots: MetricSnapshot[];
}

export interface SnapshotIngestResult {
  snapshot_id: string;
  publication_id: string;
  age_bucket_hours: number;
  revision_number: number;
  dedup_action: "inserted" | "skipped_duplicate" | "superseded_previous";
  snapshot: MetricSnapshot;
}

export interface CsvValidationRow {
  row_number: number;
  status: "valid_insert" | "valid_supersede" | "duplicate" | "rejected";
  publication_key: string | null;
  platform: string | null;
  age_bucket_hours: number | null;
  errors: string[];
  warnings: string[];
  preview_values: Record<string, unknown>;
}

export interface CsvValidationResponse {
  validation_token: string;
  import_batch_id: string;
  source_format: CsvSourceFormat;
  native_template_verified: boolean;
  file_sha256: string;
  mapping_sha256: string;
  detected_headers: string[];
  applied_mapping: Record<string, string>;
  missing_required_mappings: string[];
  rows_total: number;
  valid_count: number;
  insert_count: number;
  superseding_count: number;
  duplicate_count: number;
  rejected_count: number;
  warnings: string[];
  rows: CsvValidationRow[];
  expires_at: string;
}

export interface CsvCommitResponse {
  import_batch_id: string;
  status: string;
  rows_inserted: number;
  rows_superseded: number;
  rows_skipped_dup: number;
  rows_rejected: number;
  publications_created: number;
  deduplicated: boolean;
  receipt_rows: Array<{
    row_number: number;
    publication_id: string;
    snapshot_id: string;
    dedup_action: string;
    revision_number: number;
  }>;
}

export interface ImportBatchSummary {
  id: string;
  status: string;
  source_format: string;
  filename: string | null;
  file_sha256: string;
  mapping_sha256: string;
  rows_total: number;
  rows_inserted: number;
  rows_superseded: number;
  rows_skipped_dup: number;
  rows_rejected: number;
  created_at: string;
  committed_at: string | null;
}

export interface KpiMetricCard {
  key: string;
  label: string;
  value: number | null;
  unit: string;
  formula: string;
  method: string;
  eligible_count: number;
  numerator_total: number | null;
  denominator_total: number | null;
  unavailable_reason: string | null;
}

export interface PlatformAnalyticsSection {
  platform: PlatformType;
  metric_regime_note: string;
  eligible_publications: number;
  total_views: number | null;
  total_engaged_views?: number | null;
  total_reach?: number | null;
  total_attributed_followers?: number | null;
  views_vs_engaged_views_distinct?: boolean;
  kpis: KpiMetricCard[];
}

export interface AnalyticsPostRow {
  publication_id: string;
  edit_version_id: string;
  project_id: string;
  project_title: string;
  edit_version_number: number;
  platform: PlatformType;
  account_label: string;
  metric_regime: string;
  published_at: string;
  published_date: string;
  post_age_hours: number;
  age_bucket_hours: number;
  snapshot_id: string;
  revision_number: number;
  source: RecordSource;
  video_duration_sec: number | null;
  logged_production_hours: number;
  views: number | null;
  yt_engaged_views: number | null;
  ig_reach: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  attributed_followers_gained: number | null;
  avg_watch_duration_sec: number | null;
  engagement_rate_by_views_pct: number | null;
  follower_conversion_rate_pct: number | null;
  avg_percentage_watched: number | null;
  includes_replays_likely: boolean;
  share_rate_pct: number | null;
  followers_per_production_hour: number | null;
  null_reasons: Record<string, string>;
}

export interface ExcludedAnalyticsRow {
  publication_id: string;
  project_id: string;
  project_title: string;
  platform: PlatformType;
  account_label: string;
  published_at: string;
  exclusion_reason: string;
  detail: string;
}

export interface AnalyticsTrendPoint {
  date: string;
  publication_id: string;
  project_title: string;
  platform: PlatformType;
  views: number | null;
  engagement_rate_by_views_pct: number | null;
  avg_percentage_watched: number | null;
  attributed_followers_gained: number | null;
}

export interface AnalyticsSummaryResponse {
  workspace: "personal" | "demo";
  goal: GoalType;
  age_bucket_hours: number;
  tolerance_hours: number;
  date_from: string | null;
  date_to: string | null;
  effort_dedup_summary: {
    unique_edit_versions_published: number;
    unique_production_hours: number;
    platform_packaging_hours: number;
    youtube_attributed_subscribers?: number | null;
    instagram_attributed_follows?: number | null;
    combined_attributed_followers: number | null;
    combined_followers_per_unique_hour: number | null;
    combined_gain_overlap_note?: string;
    effort_inclusion_note?: string;
    rule_note: string;
  };
  platforms: Record<string, PlatformAnalyticsSection>;
  post_rows: AnalyticsPostRow[];
  excluded_rows: ExcludedAnalyticsRow[];
  trend_series: {
    grouping_mode: string;
    x_axis_label: string;
    y_axis_note: string;
    distinct_from_daily_account_growth: boolean;
    points: AnalyticsTrendPoint[];
  };
}

// Sprint 5 Types
export type CohortMetricKey =
  | "follower_conversion_rate_pct"
  | "engagement_rate_by_views_pct"
  | "avg_percentage_watched"
  | "share_rate_pct"
  | "followers_per_production_hour";

export interface CohortComparisonRequest {
  title?: string | null;
  workspace: "personal" | "demo";
  comparison_mode: "focal_post" | "two_groups";
  focal_publication_id?: string | null;
  group_a_publication_ids?: string[];
  group_b_publication_ids?: string[];
  goal?: GoalType | null;
  primary_metric?: CohortMetricKey | null;
  platform: PlatformType;
  metric_regime?: string | null;
  account_label?: string | null;
  age_bucket_hours: number;
  tolerance_hours?: number;
  topic_tag?: string | null;
  format_type?: "reel" | "short" | null;
  min_duration_sec?: number | null;
  max_duration_sec?: number | null;
  hook_label?: string | null;
  deduplicate_content_groups?: boolean;
  save_run?: boolean;
}

export interface CohortPostItem {
  publication_id: string;
  edit_version_id: string;
  project_id: string;
  content_group_id: string;
  project_title: string;
  edit_version_number: number;
  group_role: "focal" | "baseline" | "group_a" | "group_b";
  platform: PlatformType;
  account_label: string;
  metric_regime: string;
  topic_tag: string;
  format_type: string;
  hook_label: string | null;
  snapshot_id: string;
  snapshot_revision: number;
  actual_age_hours: number;
  video_duration_sec: number | null;
  logged_production_hours: number;
  views: number | null;
  yt_engaged_views: number | null;
  numerator: number | null;
  denominator: number | null;
  metric_value: number | null;
  source_link: string;
}

export interface CohortExcludedItem {
  publication_id: string;
  project_id: string;
  content_group_id: string;
  project_title: string;
  platform: string;
  account_label: string;
  metric_regime: string;
  primary_exclusion_reason: string;
  all_exclusion_reasons: string[];
  detail: string;
  source_link: string;
}

export interface CohortGroupStats {
  group_name: string;
  raw_post_count: number;
  independent_group_count: number;
  median: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  min_value: number | null;
  max_value: number | null;
  pooled_rate: number | null;
  pooled_numerator: number | null;
  pooled_denominator: number | null;
  unit: string;
}

export interface ComparisonRun {
  id: string;
  workspace: "personal" | "demo";
  title: string;
  comparison_mode: "focal_post" | "two_groups";
  goal: string;
  primary_metric: CohortMetricKey;
  metric_unit: string;
  platform: PlatformType;
  metric_regime: string;
  account_label: string | null;
  age_bucket_hours: number;
  tolerance_hours: number;
  insufficient_cohort: boolean;
  group_a_stats: CohortGroupStats;
  group_b_stats: CohortGroupStats;
  absolute_diff: number | null;
  absolute_diff_unit: string;
  relative_change_pct: number | null;
  relative_change_reason: string | null;
  tie_breaking_rule: string;
  tolerance_boundary_note: string;
  causal_disclaimer: string;
  warnings: string[];
  definition: Record<string, unknown>;
  included_posts: CohortPostItem[];
  excluded_posts: CohortExcludedItem[];
  input_snapshot_revisions: Record<string, unknown>;
  created_at: string;
}

export type DecisionStatus = "proposed" | "accepted" | "modified" | "rejected" | "deferred";
export type ExperimentStatus = "draft" | "running" | "awaiting_data" | "evaluated" | "cancelled";
export type VerdictType = "supported" | "refuted" | "inconclusive";

export interface Recommendation {
  id: string;
  workspace: "personal" | "demo";
  comparison_run_id: string | null;
  edit_version_id: string;
  publication_id: string | null;
  category: string;
  title: string;
  observation: string;
  recommended_action: string;
  target_metric: CohortMetricKey;
  estimated_effort_minutes: number | null;
  selection_rules: Record<string, unknown>;
  evidence_links: Array<Record<string, unknown>>;
  uncertainty_note: string;
  decision_status: DecisionStatus;
  decision_notes: string | null;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperimentOutcome {
  id: string;
  experiment_id: string;
  evaluation_version: number;
  verdict: VerdictType;
  observed_direction: "improved" | "worsened" | "no_change" | "unavailable";
  evidence_strength: "insufficient" | "weak" | "moderate";
  baseline_value: number | null;
  revised_value: number | null;
  absolute_delta: number | null;
  relative_change_pct: number | null;
  uncertainty_note: string;
  confounders_detected: Array<{ code: string; detail: string }>;
  input_snapshot_revisions: Record<string, unknown>;
  is_stale: boolean;
  stale_reason: string | null;
  sample_size_baseline: number;
  sample_size_revised: number;
  evaluated_at: string;
}

export interface ExperimentCreateRequest {
  workspace: "personal" | "demo";
  recommendation_id?: string | null;
  baseline_edit_id?: string | null;
  revised_edit_id?: string | null;
  baseline_comparison_id?: string | null;
  title: string;
  hypothesis_statement: string;
  intended_change: string;
  primary_metric?: CohortMetricKey;
  expected_direction?: "increase" | "decrease";
  baseline_value?: number | null;
  platform?: PlatformType;
  observation_window_hours?: number;
  tolerance_hours?: number;
  min_evidence_count?: number;
  practical_effect_threshold?: number | null;
  stopping_rule?: string;
  launch_immediately?: boolean;
}

export interface Experiment {
  id: string;
  workspace: "personal" | "demo";
  recommendation_id: string | null;
  baseline_edit_id: string | null;
  revised_edit_id: string | null;
  baseline_comparison_id: string | null;
  title: string;
  hypothesis_statement: string;
  intended_change: string;
  primary_metric: CohortMetricKey;
  expected_direction: "increase" | "decrease";
  baseline_value: number | null;
  eligibility_criteria: Record<string, unknown>;
  observation_window_hours: number;
  tolerance_hours: number;
  min_evidence_count: number;
  practical_effect_threshold: number | null;
  stopping_rule: string;
  plan_version: number;
  locked_plan: Record<string, unknown> | null;
  plan_locked_at: string | null;
  actual_changes_made: string | null;
  linked_publication_ids: string[];
  deviations_note: string | null;
  suggestion_implemented: boolean | null;
  status: ExperimentStatus;
  latest_outcome: ExperimentOutcome | null;
  outcomes: ExperimentOutcome[];
  created_at: string;
  updated_at: string;
}

export type TaskType = "production" | "packaging" | "experiment" | "review" | "other";
export type TaskStatus = "scheduled" | "unscheduled" | "in_progress" | "completed" | "carried_over";

export interface PlannedTask {
  id: string;
  weekly_plan_id: string;
  project_id: string | null;
  edit_version_id: string | null;
  experiment_id: string | null;
  publication_id: string | null;
  resolved_edit_version_id: string | null;
  task_type: TaskType;
  title: string;
  scheduled_date: string | null;
  priority: number;
  estimated_minutes: number;
  actual_minutes: number | null;
  status: TaskStatus;
  carry_over_from_task_id: string | null;
  notes: string | null;
  sort_order: number;
  is_dedup_shadowed: boolean;
  dedup_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface BudgetCompliance {
  budget_minutes: number;
  zero_capacity_week: boolean;
  raw_allocated_minutes: number;
  dedup_allocated_minutes: number;
  shared_edit_dedup_savings_minutes: number;
  remaining_minutes: number;
  over_budget: boolean;
  excess_minutes: number;
  actual_logged_minutes: number;
  completed_tasks_count: number;
  total_active_tasks_count: number;
  scheduled_minutes: number;
  unscheduled_minutes: number;
  overrun_warning: string | null;
  dedup_explanation: string;
}

export interface WeeklyPlanResponse {
  id: string;
  workspace: "personal" | "demo";
  week_start_date: string;
  week_end_date: string;
  timezone: string;
  budget_minutes: number;
  availability_json: Record<string, unknown>;
  notes: string | null;
  compliance: BudgetCompliance;
  tasks: PlannedTask[];
  created_at: string;
  updated_at: string;
}

export interface PortableProjectReport {
  report_schema_version: string;
  generated_at: string;
  workspace: "personal" | "demo";
  privacy_mode: string;
  outbound_network_calls: number;
  project: {
    project_id: string;
    title: string;
    topic_tag: string;
    primary_language: string;
    status: string;
    edit_count: number;
    total_logged_production_minutes: number;
    edits: Array<Record<string, unknown>>;
    publications: Array<Record<string, unknown>>;
    experiments: Array<Record<string, unknown>>;
  };
  cohort_comparisons: Array<Record<string, unknown>>;
  warnings: string[];
}

export interface PortableWeeklyReport {
  report_schema_version: string;
  generated_at: string;
  workspace: "personal" | "demo";
  week_start_date: string;
  week_end_date: string;
  timezone: string;
  privacy_mode: string;
  outbound_network_calls: number;
  weekly_plan: WeeklyPlanResponse;
  analytics_summary: Record<string, unknown>;
  recent_comparisons: Array<Record<string, unknown>>;
  experiments_summary: Array<Record<string, unknown>>;
  warnings: string[];
}
