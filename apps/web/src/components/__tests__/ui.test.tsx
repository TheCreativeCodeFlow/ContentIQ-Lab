import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { formatBytes, formatDurationMs } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/card";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

describe("Sprint 1 UI utilities and components", () => {
  it("formats duration and byte sizes deterministically", () => {
    expect(formatDurationMs(30000)).toBe("30.0s");
    expect(formatDurationMs(95000)).toBe("1m 35.0s");
    expect(formatDurationMs(null)).toBe("—");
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
});
