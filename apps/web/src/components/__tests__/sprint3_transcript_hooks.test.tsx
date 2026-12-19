import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TranscriptWorkspace } from "@/components/TranscriptWorkspace";
import { HookDiagnosticsPanel } from "@/components/HookDiagnosticsPanel";
import type {
  EditVersion,
  HookAnalysisResponse,
  SpeechAnalyticsResponse,
  TranscriptResponse,
} from "@/lib/api";

const sampleEdit: EditVersion = {
  id: "edit-1",
  project_id: "proj-1",
  version_number: 1,
  parent_edit_id: null,
  notes: "v1",
  original_filename: "sample.mp4",
  media_storage_mode: "reference_readonly",
  file_sha256: "abc123",
  file_size_bytes: 102400,
  media_format: "mp4",
  video_codec: "h264",
  audio_codec: "aac",
  duration_ms: 10000,
  width_px: 1080,
  height_px: 1920,
  fps: 30,
  logged_production_minutes: 0,
  logged_production_hours: 0,
  created_at: "2026-12-19T00:00:00Z",
  updated_at: "2026-12-19T00:00:00Z",
};

const sampleTranscript: TranscriptResponse = {
  id: "tx-1",
  edit_version_id: "edit-1",
  job_id: "job-1",
  is_current: true,
  language_mode: "auto",
  detected_language: "hi",
  asr_engine: "whisper.cpp",
  model_name: "small",
  model_version: "ggml-small.bin",
  inference_config_json: {},
  current_revision: 1,
  word_count: 10,
  needs_human_review: true,
  review_status: "needs_review",
  reviewed_at: null,
  created_at: "2026-12-19T00:00:00Z",
  updated_at: "2026-12-19T00:00:00Z",
  speech_analytics_outdated: true,
  hooks_outdated: false,
  segments: [
    {
      id: "seg-1",
      transcript_id: "tx-1",
      segment_index: 0,
      start_ms: 500,
      end_ms: 4200,
      raw_asr_text: "नमस्ते दोस्तों Why did this fail?",
      edited_text: "नमस्ते दोस्तों Why did this fail?",
      detected_script: "mixed",
      is_human_verified: false,
      revision_number: 1,
      updated_at: "2026-12-19T00:00:00Z",
    },
    {
      id: "seg-2",
      transcript_id: "tx-1",
      segment_index: 1,
      start_ms: 4500,
      end_ms: 8500,
      raw_asr_text: "Basically it works offline.",
      edited_text: "Basically it works offline.",
      detected_script: "latin",
      is_human_verified: false,
      revision_number: 1,
      updated_at: "2026-12-19T00:00:00Z",
    },
  ],
};

const sampleSpeech: SpeechAnalyticsResponse = {
  id: "sa-1",
  edit_version_id: "edit-1",
  transcript_id: "tx-1",
  transcript_revision: 1,
  is_outdated: true,
  created_at: "2026-12-19T00:00:00Z",
  updated_at: "2026-12-19T00:00:00Z",
  metrics: {
    word_count: { label: "Word Count", value: 10, unit: "words", available: true, formula: "f", inputs: {}, limitations: "l" },
    overall_wpm: { label: "Overall WPM", value: 60, unit: "WPM", available: true, formula: "f", inputs: {}, limitations: "l" },
    active_wpm: { label: "Active WPM", value: 78, unit: "WPM", available: true, formula: "f", inputs: {}, limitations: "l" },
    first_speech: { label: "First Speech", value: 500, timestamp_ms: 500, unit: "ms", available: true, formula: "f", inputs: {}, limitations: "l" },
    filler_summary: { label: "Fillers", value: 1, unit: "occurrences", available: true, formula: "f", inputs: {}, limitations: "l", items: [{ term: "basically", count: 1, needs_context_review: true }] },
    repetition_summary: { label: "Repetitions", value: 0, unit: "matches", available: true, formula: "f", inputs: {}, limitations: "l", items: [] },
    pause_summary: { label: "Pauses", value: 800, unit: "ms", available: true, formula: "f", inputs: {}, limitations: "l", merged_non_overlapping_pause_ms: 800, pause_count: 1, longest_pause_ms: 500 },
  },
};

const sampleHook: HookAnalysisResponse = {
  id: "hk-1",
  edit_version_id: "edit-1",
  transcript_id: "tx-1",
  transcript_revision: 1,
  is_outdated: false,
  window_start_ms: 0,
  window_end_ms: 3000,
  hook_label: "question",
  categories: ["question", "problem"],
  opening_text: "नमस्ते दोस्तों Why did this fail?",
  initial_silence_ms: 500,
  opening_cuts_count: 1,
  has_timing_uncertainty: true,
  rationale: "Primary 0-3s pattern: question, problem.",
  categories_json: {
    has_greeting_prefix: true,
    greeting_phrase: "नमस्ते दोस्तों",
    has_numerical_opening: false,
    technical_inputs: { initial_silence_ms: 500, cuts_3s: 1, cuts_5s: 2, cuts_10s: 2 },
    windows: {
      "3s": { window_start_ms: 0, window_end_ms: 3000, segment_ids: ["seg-1"], segment_indices: [0], text: "नमस्ते दोस्तों Why did this fail?", word_count: 6, categories: ["question"], rules: [], crosses_boundary: true, timing_uncertainty_note: "Timing uncertainty note", scene_cuts_count: 1 },
      "5s": { window_start_ms: 0, window_end_ms: 5000, segment_ids: ["seg-1", "seg-2"], segment_indices: [0, 1], text: "नमस्ते दोस्तों Why did this fail? Basically it works offline.", word_count: 10, categories: ["question"], rules: [], crosses_boundary: true, timing_uncertainty_note: null, scene_cuts_count: 2 },
      "10s": { window_start_ms: 0, window_end_ms: 10000, segment_ids: ["seg-1", "seg-2"], segment_indices: [0, 1], text: "नमस्ते दोस्तों Why did this fail? Basically it works offline.", word_count: 10, categories: ["question"], rules: [], crosses_boundary: false, timing_uncertainty_note: null, scene_cuts_count: 2 },
    },
  },
  suggestions: [
    {
      rank_order: 1,
      suggested_hook_text: "Why did this fail?",
      mechanism_reason: "Consider testing leading directly with the question.",
      evidence_refs: {
        observed_behaviour: "Greeting precedes core question.",
        timestamp_ms: 500,
        supporting_text: "नमस्ते दोस्तों Why did this fail?",
        rule_used: "greeting_before_subject",
        evidence_limitation: "Heuristic text pattern match only.",
      },
    },
  ],
  created_at: "2026-12-19T00:00:00Z",
  updated_at: "2026-12-19T00:00:00Z",
};

describe("Sprint 3 TranscriptWorkspace and HookDiagnosticsPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders multilingual transcript segments, seek control, dirty state, and speech metrics", async () => {
    const onSeek = vi.fn();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.includes("/jobs")) return new Response(JSON.stringify({ items: [], total: 0 }), { status: 200 });
      if (u.endsWith("/transcript")) return new Response(JSON.stringify(sampleTranscript), { status: 200 });
      if (u.endsWith("/speech-analytics")) return new Response(JSON.stringify(sampleSpeech), { status: 200 });
      if (u.endsWith("/revisions")) return new Response(JSON.stringify([]), { status: 200 });
      return new Response("{}", { status: 404 });
    });

    render(
      <TranscriptWorkspace
        edit={sampleEdit}
        currentTimeSec={1.0}
        onSeekToSeconds={onSeek}
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId("transcript-segment-0")).toBeInTheDocument();
    });
    expect(screen.getByTestId("outdated-analytics-banner")).toBeInTheDocument();
    expect(screen.getByText(/78 WPM/)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("seek-segment-1"));
    expect(onSeek).toHaveBeenCalledWith(4.5);

    const ta = screen.getByLabelText("Transcript segment 1 text");
    fireEvent.change(ta, { target: { value: "नमस्ते दोस्तों Why did this fail? (Updated)" } });
    expect(screen.getByTestId("unsaved-transcript-banner")).toBeInTheDocument();
  });

  it("renders HookDiagnosticsPanel uncertainty, categories, window tabs, and editable templates", async () => {
    const onSeek = vi.fn();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url).endsWith("/hooks")) {
        return new Response(JSON.stringify(sampleHook), { status: 200 });
      }
      return new Response("{}", { status: 404 });
    });

    render(<HookDiagnosticsPanel edit={sampleEdit} onSeekToSeconds={onSeek} />);

    await waitFor(() => {
      expect(screen.getByTestId("hook-timing-uncertainty-alert")).toBeInTheDocument();
    });
    expect(screen.getByText("Primary: question")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Why did this fail?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "First 5s" }));
    expect(screen.getByText(/Basically it works offline/)).toBeInTheDocument();
  });
});
