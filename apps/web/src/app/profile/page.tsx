"use client";

import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api, ApiError, type GoalType, type LanguageCode } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const LANGUAGES: { value: LanguageCode; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi" },
  { value: "hinglish", label: "Hinglish" },
];

export default function CreatorProfilePage() {
  const [displayName, setDisplayName] = useState("");
  const [goal, setGoal] = useState<GoalType>("follower_growth");
  const [budget, setBudget] = useState("6.0");
  const [languages, setLanguages] = useState<LanguageCode[]>(["en", "hinglish"]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getProfile()
      .then((prof) => {
        setDisplayName(prof.display_name);
        setGoal(prof.primary_goal);
        setBudget(String(prof.weekly_budget_hours));
        setLanguages(prof.preferred_languages);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load profile."))
      .finally(() => setLoading(false));
  }, []);

  function toggleLang(lang: LanguageCode) {
    setLanguages((prev) =>
      prev.includes(lang) ? (prev.length > 1 ? prev.filter((l) => l !== lang) : prev) : [...prev, lang],
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setStatus(null);
    const parsedBudget = Number.parseFloat(budget);
    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0) {
      setError("Weekly production budget must be greater than 0 hours.");
      return;
    }
    setSaving(true);
    try {
      const updated = await api.updateProfile({
        display_name: displayName.trim() || "Creator",
        primary_goal: goal,
        weekly_budget_hours: parsedBudget,
        preferred_languages: languages,
      });
      setDisplayName(updated.display_name);
      setBudget(String(updated.weekly_budget_hours));
      setStatus("Creator profile saved to PostgreSQL.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">Creator Profile</h1>
        <p className="mt-1 text-sm text-slate-400">
          Define your optimization goal, weekly time cap, and content languages.
        </p>
      </div>

      {loading ? (
        <Card className="text-sm text-slate-400">Loading creator profile...</Card>
      ) : (
        <Card className="max-w-2xl space-y-5">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="prof-name" className="mb-1 block text-sm font-medium text-slate-200">
                Creator Display Name
              </label>
              <input
                id="prof-name"
                type="text"
                required
                value={displayName}
                onChange={(ev) => setDisplayName(ev.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              />
            </div>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-200">Primary Optimization Goal</legend>
              <div className="grid gap-2 sm:grid-cols-3">
                {[
                  { value: "follower_growth", label: "Follower Growth" },
                  { value: "retention_depth", label: "Retention Depth" },
                  { value: "share_reach", label: "Share & Reach" },
                ].map((item) => (
                  <label
                    key={item.value}
                    className={`flex cursor-pointer items-center gap-2 rounded-lg border p-3 text-sm ${
                      goal === item.value
                        ? "border-sky-400 bg-sky-400/10 text-sky-100"
                        : "border-slate-800 bg-slate-950 text-slate-300"
                    }`}
                  >
                    <input
                      type="radio"
                      name="primary_goal"
                      value={item.value}
                      checked={goal === item.value}
                      onChange={() => setGoal(item.value as GoalType)}
                    />
                    <span>{item.label}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            <div>
              <label htmlFor="prof-budget" className="mb-1 block text-sm font-medium text-slate-200">
                Weekly Production Time Budget (hours)
              </label>
              <input
                id="prof-budget"
                type="number"
                step="0.5"
                min="0.5"
                max="168"
                required
                value={budget}
                onChange={(ev) => setBudget(ev.target.value)}
                aria-describedby="prof-budget-help"
                className="w-40 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              />
              <p id="prof-budget-help" className="mt-1 text-xs text-slate-400">
                Balances content production alongside academics, placements, or GATE prep.
              </p>
            </div>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-200">Preferred Languages</legend>
              <div className="flex flex-wrap gap-4">
                {LANGUAGES.map((lang) => (
                  <label key={lang.value} className="inline-flex cursor-pointer items-center gap-2 text-sm text-slate-200">
                    <input
                      type="checkbox"
                      checked={languages.includes(lang.value)}
                      onChange={() => toggleLang(lang.value)}
                    />
                    <span>{lang.label}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            {error && (
              <p role="alert" className="text-xs text-rose-300">
                {error}
              </p>
            )}
            {status && (
              <p role="status" aria-live="polite" className="text-xs text-emerald-300">
                {status}
              </p>
            )}

            <Button type="submit" disabled={saving}>
              <Save className="h-4 w-4" aria-hidden="true" />
              {saving ? "Saving..." : "Save Profile"}
            </Button>
          </form>
        </Card>
      )}
    </div>
  );
}
