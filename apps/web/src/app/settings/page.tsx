"use client";

import React, { useEffect, useState } from "react";
import { RefreshCw, Shield } from "lucide-react";
import { api, ApiError, type HealthResponse } from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      setHealth(await api.getHealth());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Health check failed.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Settings & Diagnostics</h1>
          <p className="mt-1 text-sm text-slate-400">
            Local runtime verification, security posture, and deferred milestone feature flags.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh Health
        </Button>
      </div>

      {error && (
        <Card className="border-rose-500/40 bg-rose-500/10 text-xs text-rose-200" role="alert">
          {error}
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-base font-semibold text-slate-50">Local Stack Health</h2>
          {loading || !health ? (
            <p className="text-sm text-slate-400">Checking services...</p>
          ) : (
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-slate-400">Overall Status</dt>
                <dd className="mt-1">
                  <Badge tone={health.status === "ok" ? "success" : "warn"}>{health.status}</Badge>
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">PostgreSQL</dt>
                <dd className="mt-1">
                  <Badge tone={health.database === "connected" ? "success" : "danger"}>
                    {health.database}
                  </Badge>
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">FFmpeg / FFprobe</dt>
                <dd className="mt-1">
                  <Badge tone={health.ffmpeg_available && health.ffprobe_available ? "success" : "danger"}>
                    {health.ffmpeg_available && health.ffprobe_available ? "Available" : "Missing"}
                  </Badge>
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">Free Local Disk</dt>
                <dd className="mt-1 font-mono text-slate-100">{health.free_disk_gb} GB</dd>
              </div>
            </dl>
          )}
        </Card>

        <Card className="space-y-4">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-50">
            <Shield className="h-4 w-4 text-emerald-400" aria-hidden="true" />
            Privacy & Deferred Feature Flags
          </h2>
          <ul className="space-y-2 text-xs text-slate-300">
            <li className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span>Network Binding Mode</span>
              <Badge tone="success">127.0.0.1 Loopback Only</Badge>
            </li>
            <li className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span>Whisper ASR / Hooks (Sprint 2+)</span>
              <Badge tone="neutral">Disabled (M2)</Badge>
            </li>
            <li className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span>Live OAuth API Sync (M4)</span>
              <Badge tone="neutral">
                {health?.feature_flags.live_api_sync ? "Enabled" : "Disabled (false)"}
              </Badge>
            </li>
            <li className="flex items-center justify-between">
              <span>Predictive Forecasting Gate (M4)</span>
              <Badge tone="neutral">
                {health?.feature_flags.forecasting ? "Enabled" : "Disabled (false)"}
              </Badge>
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
