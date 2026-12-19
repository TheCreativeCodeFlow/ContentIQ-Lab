"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Plus,
  Trash2,
} from "lucide-react";
import {
  api,
  ApiError,
  type TaskType,
  type WeeklyPlanResponse,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

function getMondayIso(d: Date): string {
  const copy = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const day = copy.getUTCDay();
  const diff = (day === 0 ? -6 : 1) - day;
  copy.setUTCDate(copy.getUTCDate() + diff);
  return copy.toISOString().slice(0, 10);
}

export default function WeeklyPlannerPage() {
  const [workspace, setWorkspace] = useState<"personal" | "demo">("personal");
  const [weekStart, setWeekStart] = useState<string>(() => getMondayIso(new Date()));
  const [timezone, setTimezone] = useState<string>("UTC");
  const [plan, setPlan] = useState<WeeklyPlanResponse | null>(null);
  const [budgetEdit, setBudgetEdit] = useState<number>(360);

  const [title, setTitle] = useState<string>("");
  const [taskType, setTaskType] = useState<TaskType>("production");
  const [estimatedMinutes, setEstimatedMinutes] = useState<number>(60);
  const [priority, setPriority] = useState<number>(2);
  const [scheduledDate, setScheduledDate] = useState<string>("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadPlan = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getWeeklyPlan(weekStart, workspace, timezone);
      setPlan(data);
      setBudgetEdit(data.budget_minutes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load weekly plan.");
    } finally {
      setLoading(false);
    }
  }, [weekStart, workspace, timezone]);

  useEffect(() => {
    void loadPlan();
  }, [loadPlan]);

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const updated = await api.updateWeeklyPlan({
        workspace,
        week_start_date: weekStart,
        timezone,
        budget_minutes: budgetEdit,
      });
      setPlan(updated);
      setNotice(`Saved weekly capacity budget: ${updated.budget_minutes} min.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update budget.");
    }
  };

  const handleAddTask = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const updated = await api.createPlannedTask({
        workspace,
        week_start_date: weekStart,
        timezone,
        task_type: taskType,
        title,
        priority,
        estimated_minutes: estimatedMinutes,
        scheduled_date: scheduledDate || null,
      });
      setPlan(updated);
      setTitle("");
      setScheduledDate("");
      setNotice("Task added to weekly plan.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add task.");
    }
  };

  const handleComplete = async (taskId: string, estMins: number) => {
    setError(null);
    try {
      const updated = await api.updatePlannedTask(taskId, {
        status: "completed",
        actual_minutes: estMins,
      });
      setPlan(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark task complete.");
    }
  };

  const handleCarryOver = async (taskId: string) => {
    setError(null);
    const cur = new Date(`${weekStart}T00:00:00Z`);
    cur.setUTCDate(cur.getUTCDate() + 7);
    const nextWeek = cur.toISOString().slice(0, 10);
    try {
      await api.carryOverPlannedTask(taskId, { target_week_start_date: nextWeek });
      setNotice(`Task carried over to week ${nextWeek}.`);
      await loadPlan();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to carry over task.");
    }
  };

  const handleDeleteTask = async (taskId: string) => {
    setError(null);
    try {
      const updated = await api.deletePlannedTask(taskId);
      setPlan(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete task.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Weekly 6-Hour Planner
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-300">
            Schedule production, packaging, experiments, and review tasks inside a realistic 360-minute
            weekly capacity with shared-edit deduplication and explicit overrun warnings.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="pln-ws" className="text-xs text-slate-300">
            Workspace
          </label>
          <select
            id="pln-ws"
            value={workspace}
            onChange={(e) => setWorkspace(e.target.value as "personal" | "demo")}
            className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-sm text-slate-100"
          >
            <option value="personal">Personal Workspace</option>
            <option value="demo">Synthetic Demo</option>
          </select>

          <label htmlFor="pln-week" className="text-xs text-slate-300">
            Week Start
          </label>
          <input
            id="pln-week"
            type="date"
            value={weekStart}
            onChange={(e) => setWeekStart(e.target.value)}
            className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-sm text-slate-100"
          />

          <label htmlFor="pln-tz" className="text-xs text-slate-300">
            Timezone
          </label>
          <select
            id="pln-tz"
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
            className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-sm text-slate-100"
          >
            <option value="UTC">UTC</option>
            <option value="Asia/Kolkata">Asia/Kolkata</option>
            <option value="America/New_York">America/New_York</option>
          </select>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}
      {notice && (
        <div
          role="status"
          className="rounded-lg border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200"
        >
          {notice}
        </div>
      )}

      {plan && (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <form onSubmit={handleSaveBudget} className="space-y-2">
                <label htmlFor="pln-budget" className="block text-xs font-medium text-slate-400">
                  Weekly Time Budget (minutes)
                </label>
                <div className="flex items-center gap-2">
                  <input
                    id="pln-budget"
                    type="number"
                    min={0}
                    max={10080}
                    value={budgetEdit}
                    onChange={(e) => setBudgetEdit(Number(e.target.value))}
                    className="min-h-[38px] w-28 rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
                  />
                  <Button type="submit" size="sm" variant="secondary">
                    Update Budget
                  </Button>
                </div>
                <p className="text-[11px] text-slate-400">
                  Window: {plan.week_start_date} – {plan.week_end_date} ({plan.timezone})
                </p>
              </form>
            </Card>

            <Card>
              <p className="text-xs font-medium text-slate-400">Deduplicated Planned vs Remaining</p>
              <p className="mt-1 text-2xl font-bold text-slate-50">
                {plan.compliance.dedup_allocated_minutes}m / {plan.budget_minutes}m
              </p>
              <p
                className={`mt-1 text-xs font-medium ${
                  plan.compliance.over_budget ? "text-amber-300" : "text-emerald-300"
                }`}
              >
                {plan.compliance.over_budget
                  ? `Excess: +${plan.compliance.excess_minutes} min over budget`
                  : `Remaining: ${plan.compliance.remaining_minutes} min`}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                {plan.compliance.dedup_explanation}
              </p>
            </Card>

            <Card>
              <p className="text-xs font-medium text-slate-400">Execution &amp; Time Allocation</p>
              <p className="mt-1 text-2xl font-bold text-sky-200">
                {plan.compliance.actual_logged_minutes}m actual
              </p>
              <p className="mt-1 text-xs text-slate-300">
                Completed {plan.compliance.completed_tasks_count} /{" "}
                {plan.compliance.total_active_tasks_count} active tasks
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                Scheduled: {plan.compliance.scheduled_minutes}m • Unscheduled:{" "}
                {plan.compliance.unscheduled_minutes}m
              </p>
            </Card>
          </div>

          {plan.compliance.overrun_warning && (
            <div
              role="status"
              className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-950/30 p-3 text-xs text-amber-100"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
              <span>{plan.compliance.overrun_warning}</span>
            </div>
          )}
        </>
      )}

      <Card className="space-y-4">
        <h2 className="text-base font-semibold text-slate-100">Add Planned Task</h2>
        <form onSubmit={handleAddTask} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <label htmlFor="task-title" className="block text-xs font-medium text-slate-300">
              Task Title
            </label>
            <input
              id="task-title"
              required
              minLength={2}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Packaging thumbnail & YT title"
              className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="task-type" className="block text-xs font-medium text-slate-300">
              Task Type
            </label>
            <select
              id="task-type"
              value={taskType}
              onChange={(e) => setTaskType(e.target.value as TaskType)}
              className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
            >
              <option value="production">Production</option>
              <option value="packaging">Packaging</option>
              <option value="experiment">Experiment</option>
              <option value="review">Review</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div>
            <label htmlFor="task-mins" className="block text-xs font-medium text-slate-300">
              Est. Minutes &amp; Prio
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="task-mins"
                type="number"
                min={0}
                max={2400}
                value={estimatedMinutes}
                onChange={(e) => setEstimatedMinutes(Number(e.target.value))}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
              <select
                aria-label="Priority"
                value={priority}
                onChange={(e) => setPriority(Number(e.target.value))}
                className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-950 px-2 text-sm text-slate-100"
              >
                {[1, 2, 3, 4, 5].map((p) => (
                  <option key={p} value={p}>
                    P{p}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="task-date" className="block text-xs font-medium text-slate-300">
              Scheduled Date (opt)
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="task-date"
                type="date"
                value={scheduledDate}
                onChange={(e) => setScheduledDate(e.target.value)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-2 text-sm text-slate-100"
              />
              <Button type="submit" disabled={loading} aria-label="Add Planned Task">
                <Plus className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </form>
      </Card>

      <Card className="space-y-3 overflow-x-auto">
        <h2 className="text-base font-semibold text-slate-100">
          Scheduled &amp; Backlog Tasks ({plan?.tasks.length ?? 0})
        </h2>
        <table className="w-full text-left text-xs text-slate-200">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400">
              <th className="py-2 pr-2">Prio</th>
              <th className="py-2 pr-2">Title</th>
              <th className="py-2 pr-2">Type</th>
              <th className="py-2 pr-2">Scheduled</th>
              <th className="py-2 pr-2">Estimate / Actual</th>
              <th className="py-2 pr-2">Status</th>
              <th className="py-2">Actions</th>
            </tr>
          </thead>
          <tbody>
            {(plan?.tasks ?? []).map((t) => (
              <tr key={t.id} className="border-b border-slate-900">
                <td className="py-2 pr-2 font-mono">P{t.priority}</td>
                <td className="py-2 pr-2">
                  <div className="font-medium text-slate-100">{t.title}</div>
                  {t.is_dedup_shadowed && t.dedup_note && (
                    <div className="text-[11px] text-amber-200">{t.dedup_note}</div>
                  )}
                </td>
                <td className="py-2 pr-2">{t.task_type}</td>
                <td className="py-2 pr-2">{t.scheduled_date ?? "Unscheduled"}</td>
                <td className="py-2 pr-2">
                  {t.estimated_minutes}m / {t.actual_minutes ?? "-"}m
                </td>
                <td className="py-2 pr-2">
                  <Badge tone={t.status === "completed" ? "success" : "neutral"}>{t.status}</Badge>
                </td>
                <td className="py-2 flex flex-wrap gap-1.5">
                  {t.status !== "completed" && t.status !== "carried_over" && (
                    <>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() => handleComplete(t.id, t.estimated_minutes)}
                      >
                        <CheckCircle2 className="mr-1 h-3 w-3" /> Done
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => handleCarryOver(t.id)}
                      >
                        <ArrowRight className="mr-1 h-3 w-3" /> Next Week
                      </Button>
                    </>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete ${t.title}`}
                    onClick={() => handleDeleteTask(t.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-300" />
                  </Button>
                </td>
              </tr>
            ))}
            {(!plan || plan.tasks.length === 0) && (
              <tr>
                <td colSpan={7} className="py-4 text-center text-slate-400">
                  No tasks planned for {weekStart}.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
