"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Clock, Pencil, Plus, Trash2 } from "lucide-react";
import {
  ACTIVITY_OPTIONS,
  api,
  ApiError,
  type ActivityType,
  type EditVersion,
  type TimeLog,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function TimeTrackerPanel({
  edit,
  onEffortChanged,
}: {
  edit: EditVersion;
  onEffortChanged: (minutes: number) => void;
}) {
  const [logs, setLogs] = useState<TimeLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [activity, setActivity] = useState<ActivityType>("editing");
  const [minutes, setMinutes] = useState("45");
  const [notes, setNotes] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editMinutes, setEditMinutes] = useState("");
  const [editActivity, setEditActivity] = useState<ActivityType>("editing");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const items = await api.listTimeLogs(edit.id);
      setLogs(items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load time logs.");
    } finally {
      setLoading(false);
    }
  }, [edit.id]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const parsed = Number.parseInt(minutes, 10);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      setError("Duration must be at least 1 minute.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.createTimeLog(edit.id, {
        activity_type: activity,
        duration_minutes: parsed,
        notes: notes.trim() || null,
      });
      const next = [created, ...logs];
      setLogs(next);
      setNotes("");
      onEffortChanged(next.reduce((acc, row) => acc + row.duration_minutes, 0));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save time entry.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSaveUpdate(logId: string) {
    setError(null);
    const parsed = Number.parseInt(editMinutes, 10);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      setError("Updated duration must be at least 1 minute.");
      return;
    }
    try {
      const updated = await api.updateTimeLog(logId, {
        activity_type: editActivity,
        duration_minutes: parsed,
      });
      const next = logs.map((l) => (l.id === logId ? updated : l));
      setLogs(next);
      setEditingId(null);
      onEffortChanged(next.reduce((acc, row) => acc + row.duration_minutes, 0));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update time log.");
    }
  }

  async function handleDelete(logId: string) {
    setError(null);
    try {
      const res = await api.deleteTimeLog(logId);
      setLogs((prev) => prev.filter((l) => l.id !== logId));
      onEffortChanged(res.logged_production_minutes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete time entry.");
    }
  }

  const totalMinutes = logs.reduce((sum, l) => sum + l.duration_minutes, 0);

  return (
    <Card className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-50">
            <Clock className="h-4 w-4 text-sky-400" aria-hidden="true" />
            Production Time Log — Edit v{edit.version_number}
          </h2>
          <p className="text-xs text-slate-400">
            Effort is owned by this edit version so future cross-posts never double-count hours.
          </p>
        </div>
        <Badge tone="accent" data-testid="edit-total-hours">
          {totalMinutes} min ({(totalMinutes / 60).toFixed(2)} hrs)
        </Badge>
      </div>

      <form onSubmit={handleAdd} className="grid gap-3 sm:grid-cols-12">
        <div className="sm:col-span-4">
          <label htmlFor={`activity-${edit.id}`} className="mb-1 block text-xs font-medium text-slate-300">
            Activity
          </label>
          <select
            id={`activity-${edit.id}`}
            value={activity}
            onChange={(ev) => setActivity(ev.target.value as ActivityType)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
          >
            {ACTIVITY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="sm:col-span-2">
          <label htmlFor={`minutes-${edit.id}`} className="mb-1 block text-xs font-medium text-slate-300">
            Minutes
          </label>
          <input
            id={`minutes-${edit.id}`}
            type="number"
            min="1"
            max="10080"
            value={minutes}
            onChange={(ev) => setMinutes(ev.target.value)}
            required
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
          />
        </div>

        <div className="sm:col-span-4">
          <label htmlFor={`notes-${edit.id}`} className="mb-1 block text-xs font-medium text-slate-300">
            Notes (optional)
          </label>
          <input
            id={`notes-${edit.id}`}
            type="text"
            value={notes}
            onChange={(ev) => setNotes(ev.target.value)}
            placeholder="e.g. DaVinci timeline polish"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500"
          />
        </div>

        <div className="flex items-end sm:col-span-2">
          <Button type="submit" disabled={submitting} className="w-full">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Log
          </Button>
        </div>
      </form>

      {error && (
        <p role="alert" className="text-xs text-rose-300">
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-xs text-slate-400">Loading time entries...</p>
      ) : logs.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-800 p-4 text-center text-xs text-slate-400">
          No production minutes logged for Edit v{edit.version_number} yet.
        </p>
      ) : (
        <div
          tabIndex={0}
          role="region"
          aria-labelledby={`time-table-caption-${edit.id}`}
          className="overflow-x-auto rounded-lg border border-slate-800"
        >
          <table className="w-full text-left text-sm">
            <caption id={`time-table-caption-${edit.id}`} className="sr-only">
              Production time entries for Edit v{edit.version_number}
            </caption>
            <thead className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase text-slate-400">
              <tr>
                <th scope="col" className="px-3 py-2.5">Activity</th>
                <th scope="col" className="px-3 py-2.5">Duration</th>
                <th scope="col" className="px-3 py-2.5">Notes</th>
                <th scope="col" className="px-3 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {logs.map((entry) => {
                const isEditing = editingId === entry.id;
                const label =
                  ACTIVITY_OPTIONS.find((o) => o.value === entry.activity_type)?.label ??
                  entry.activity_type;
                return (
                  <tr key={entry.id} className="hover:bg-slate-800/30">
                    <td className="px-3 py-2.5 text-slate-200">
                      {isEditing ? (
                        <select
                          aria-label="Edit activity type"
                          value={editActivity}
                          onChange={(ev) => setEditActivity(ev.target.value as ActivityType)}
                          className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
                        >
                          {ACTIVITY_OPTIONS.map((o) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        label
                      )}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-slate-100">
                      {isEditing ? (
                        <input
                          aria-label="Edit duration minutes"
                          type="number"
                          min="1"
                          value={editMinutes}
                          onChange={(ev) => setEditMinutes(ev.target.value)}
                          className="w-20 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
                        />
                      ) : (
                        `${entry.duration_minutes}m`
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-xs text-slate-400">{entry.notes ?? "—"}</td>
                    <td className="px-3 py-2.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {isEditing ? (
                          <>
                            <Button size="sm" onClick={() => handleSaveUpdate(entry.id)}>
                              Save
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => setEditingId(null)}
                            >
                              Cancel
                            </Button>
                          </>
                        ) : (
                          <>
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={`Edit time entry ${label} ${entry.duration_minutes} minutes`}
                              onClick={() => {
                                setEditingId(entry.id);
                                setEditActivity(entry.activity_type);
                                setEditMinutes(String(entry.duration_minutes));
                              }}
                            >
                              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={`Delete time entry ${label} ${entry.duration_minutes} minutes`}
                              onClick={() => handleDelete(entry.id)}
                            >
                              <Trash2 className="h-3.5 w-3.5 text-rose-400" aria-hidden="true" />
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
