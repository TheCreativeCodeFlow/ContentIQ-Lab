import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { formatBytes, formatDurationMs, formatTimestampMs } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/card";
import { InteractiveTimeline } from "@/components/InteractiveTimeline";
import type { TechnicalObservation } from "@/lib/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

describe("Sprint 1 & Sprint 2 UI utilities and components", () => {
  it("formats duration, timestamps, and byte sizes deterministically", () => {
    expect(formatDurationMs(30000)).toBe("30.0s");
    expect(formatDurationMs(95000)).toBe("1m 35.0s");
    expect(formatDurationMs(null)).toBe("—");
    expect(formatTimestampMs(4200)).toBe("00:04.20");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(2 * 1024 * 1024)).toBe("2.00 MB");
  });

  it("renders accessible Button and Badge", () => {
    render(
      <div>
        <Button>Create Project</Button>
        <Badge tone="success">127.0.0.1 Local</Badge>
      </div>,
    );
    expect(screen.getByRole("button", { name: "Create Project" })).toBeInTheDocument();
    expect(screen.getByText("127.0.0.1 Local")).toBeInTheDocument();
  });

  it("renders InteractiveTimeline with symbol markers, filters, and click-to-seek", () => {
    const onSeek = vi.fn();
    const onFilter = vi.fn();
    const sampleObs: TechnicalObservation[] = [
      {
        id: "obs-1",
        edit_version_id: "edit-1",
        job_id: "job-1",
        obs_type: "pause",
        start_ms: 1500,
        end_ms: 3000,
        duration_ms: 1500,
        metric_value: 1.5,
        unit: "s",
        threshold_value: -35,
        severity: "info",
        detector_source: "ffmpeg_silencedetect",
        detector_version: "ffmpeg-7.0::silencedetect",
        explanation: "Silence detected between 00:01.50 and 00:03.00.",
        suggested_action: "Review pause pacing.",
        details_json: {},
        created_at: "2026-12-19T00:00:00Z",
      },
      {
        id: "obs-2",
        edit_version_id: "edit-1",
        job_id: "job-1",
        obs_type: "scene_cut",
        start_ms: 4200,
        end_ms: 4200,
        duration_ms: 0,
        metric_value: 41.2,
        unit: "scd_score",
        threshold_value: 10,
        severity: "info",
        detector_source: "ffmpeg_scdet",
        detector_version: "ffmpeg-7.0::scdet",
        explanation: "Scene change at 00:04.20.",
        suggested_action: "Inspect cut.",
        details_json: {},
        created_at: "2026-12-19T00:00:00Z",
      },
    ];

    render(
      <InteractiveTimeline
        durationMs={10000}
        currentTimeSec={1.0}
        observations={sampleObs}
        categoryFilter="all"
        onCategoryChange={onFilter}
        onSeekToSeconds={onSeek}
      />,
    );

    const cutBtn = screen.getByTestId("timeline-marker-scene_cut-1");
    expect(cutBtn).toBeInTheDocument();
    fireEvent.click(cutBtn);
    expect(onSeek).toHaveBeenCalledWith(4.2);

    fireEvent.click(screen.getByTestId("timeline-filter-silence"));
    expect(onFilter).toHaveBeenCalledWith("silence");
  });
});
