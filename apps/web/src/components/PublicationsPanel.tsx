"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, History, Pencil, Plus, RefreshCw, Share2 } from "lucide-react";
import {
  api,
  ApiError,
  type EditVersion,
  type PlatformType,
  type Publication,
  type PublicationDetail,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const AGE_BUCKET_OPTIONS = [
  { value: 6, label: "6 hours" },
  { value: 12, label: "12 hours" },
  { value: 24, label: "24 hours (1d)" },
  { value: 48, label: "48 hours (2d)" },
  { value: 72, label: "72 hours (3d)" },
  { value: 168, label: "168 hours (7d)" },
  { value: 336, label: "336 hours (14d)" },
  { value: 720, label: "720 hours (30d)" },
];

export function PublicationsPanel({
  edit,
  onChanged,
}: {
  edit: EditVersion;
  onChanged?: () => void;
}) {
  const [publications, setPublications] = useState<Publication[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Create publication form
  const [showCreate, setShowCreate] = useState(false);
  const [platform, setPlatform] = useState<PlatformType>("youtube_shorts");
  const [accountLabel, setAccountLabel] = useState("primary");
  const [externalPostId, setExternalPostId] = useState("");
  const [permalink, setPermalink] = useState("");
  const [publishedAt, setPublishedAt] = useState("2026-12-01T10:00:00Z");
  const [publishedTz, setPublishedTz] = useState("UTC");
  const [packagingMin, setPackagingMin] = useState("15");
  const [pubNotes, setPubNotes] = useState("");
  const [submittingPub, setSubmittingPub] = useState(false);

  // Expanded publication detail (snapshot + edit forms + revision history)
  const [expandedPubId, setExpandedPubId] = useState<string | null>(null);
  const [pubDetail, setPubDetail] = useState<PublicationDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Snapshot ingestion form state
  const [ageBucket, setAgeBucket] = useState<number>(48);
  const [capturedAt, setCapturedAt] = useState("2026-12-03T10:00:00Z");
  const [postAgeHours, setPostAgeHours] = useState("48.0");
  const [views, setViews] = useState("1000");
  const [likes, setLikes] = useState("60");
  const [comments, setComments] = useState("10");
  const [shares, setShares] = useState("5");
  const [followers, setFollowers] = useState("12");
  const [avgWatch, setAvgWatch] = useState("18.0");
  const [igReach, setIgReach] = useState("");
  const [igSaved, setIgSaved] = useState("");
  const [igSkipRate, setIgSkipRate] = useState("");
  const [ytEngaged, setYtEngaged] = useState("");
  const [ytStayed, setYtStayed] = useState("");
  const [correctionReason, setCorrectionReason] = useState("");
  const [submittingSnap, setSubmittingSnap] = useState(false);

  // Publication metadata correction state
  const [editingPubId, setEditingPubId] = useState<string | null>(null);
  const [editNotes, setEditNotes] = useState("");
  const [editPackagingMin, setEditPackagingMin] = useState("0");
  const [editChangeReason, setEditChangeReason] = useState("");
  const [savingPubPatch, setSavingPubPatch] = useState(false);

  const loadPublications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listPublications({
        edit_version_id: edit.id,
        status: showArchived ? "all" : "active",
      });
      setPublications(Array.isArray(res) ? res : []);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load publications.");
    } finally {
      setLoading(false);
    }
  }, [edit.id, showArchived]);

  const loadDetail = useCallback(async (pubId: string) => {
    setLoadingDetail(true);
    try {
      const detail = await api.getPublication(pubId);
      setPubDetail(detail);
      const active48 = detail.snapshots.find((s) => s.is_active && s.age_bucket_hours === 48);
      if (active48) {
        setAgeBucket(active48.age_bucket_hours);
        setCapturedAt(active48.captured_at);
        setPostAgeHours(String(active48.post_age_hours));
        setViews(active48.views !== null ? String(active48.views) : "");
        setLikes(active48.likes !== null ? String(active48.likes) : "");
        setComments(active48.comments !== null ? String(active48.comments) : "");
        setShares(active48.shares !== null ? String(active48.shares) : "");
        setFollowers(
          active48.attributed_followers_gained !== null
            ? String(active48.attributed_followers_gained)
            : "",
        );
        setAvgWatch(
          active48.avg_watch_duration_sec !== null
            ? String(active48.avg_watch_duration_sec)
            : "",
        );
        setIgReach(active48.ig_reach !== null ? String(active48.ig_reach) : "");
        setIgSaved(active48.ig_saved !== null ? String(active48.ig_saved) : "");
        setIgSkipRate(
          active48.ig_reels_skip_rate !== null ? String(active48.ig_reels_skip_rate) : "",
        );
        setYtEngaged(
          active48.yt_engaged_views !== null ? String(active48.yt_engaged_views) : "",
        );
        setYtStayed(
          active48.yt_stayed_to_watch_pct !== null ? String(active48.yt_stayed_to_watch_pct) : "",
        );
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load publication details.");
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    setExpandedPubId(null);
    setPubDetail(null);
    void loadPublications();
  }, [loadPublications]);

  const handleCreatePub = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingPub(true);
    setError(null);
    setBanner(null);
    try {
      const created = await api.createPublication({
        edit_version_id: edit.id,
        platform,
        account_label: accountLabel.trim() || "primary",
        external_post_id: externalPostId.trim() || null,
        permalink: permalink.trim() || null,
        published_at: publishedAt.trim(),
        published_timezone: publishedTz.trim() || "UTC",
        packaging_minutes: Number(packagingMin) || 0,
        notes: pubNotes.trim() || null,
      });
      setBanner(
        `Publication recorded on ${created.platform} (${created.external_post_id ?? created.manual_identity_key}).`,
      );
      setExternalPostId("");
      setPermalink("");
      setPubNotes("");
      setShowCreate(false);
      await loadPublications();
      setExpandedPubId(created.id);
      await loadDetail(created.id);
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create publication.");
    } finally {
      setSubmittingPub(false);
    }
  };

  const handleToggleExpand = async (pubId: string) => {
    if (expandedPubId === pubId) {
      setExpandedPubId(null);
      setPubDetail(null);
      return;
    }
    setExpandedPubId(pubId);
    await loadDetail(pubId);
  };

  const parseOptInt = (v: string): number | null => {
    const t = v.trim();
    return t === "" ? null : Number.parseInt(t, 10);
  };
  const parseOptFloat = (v: string): number | null => {
    const t = v.trim();
    return t === "" ? null : Number.parseFloat(t);
  };

  const handleSaveSnapshot = async (e: React.FormEvent, pub: Publication) => {
    e.preventDefault();
    setSubmittingSnap(true);
    setError(null);
    setBanner(null);
    try {
      const res = await api.ingestSnapshot(pub.id, {
        captured_at: capturedAt.trim(),
        post_age_hours: Number.parseFloat(postAgeHours) || ageBucket,
        age_bucket_hours: ageBucket,
        source: "manual",
        correction_reason: correctionReason.trim() || null,
        views: parseOptInt(views),
        likes: parseOptInt(likes),
        comments: parseOptInt(comments),
        shares: parseOptInt(shares),
        attributed_followers_gained: parseOptInt(followers),
        avg_watch_duration_sec: parseOptFloat(avgWatch),
        ig_reach: pub.platform === "instagram_reels" ? parseOptInt(igReach) : null,
        ig_saved: pub.platform === "instagram_reels" ? parseOptInt(igSaved) : null,
        ig_reels_skip_rate: pub.platform === "instagram_reels" ? parseOptFloat(igSkipRate) : null,
        yt_engaged_views: pub.platform === "youtube_shorts" ? parseOptInt(ytEngaged) : null,
        yt_stayed_to_watch_pct: pub.platform === "youtube_shorts" ? parseOptFloat(ytStayed) : null,
      });
      if (res.dedup_action === "superseded_previous") {
        setBanner(
          `Snapshot updated for ${res.age_bucket_hours}h bucket -> revision #${res.revision_number} active (previous revision retained cleanly).`,
        );
      } else if (res.dedup_action === "skipped_duplicate") {
        setBanner(
          `Exact snapshot values already active at revision #${res.revision_number}; duplicate row skipped.`,
        );
      } else {
        setBanner(
          `Snapshot recorded for ${res.age_bucket_hours}h bucket (revision #${res.revision_number}).`,
        );
      }
      setCorrectionReason("");
      await loadPublications();
      await loadDetail(pub.id);
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save metric snapshot.");
    } finally {
      setSubmittingSnap(false);
    }
  };

  const handlePatchPublication = async (e: React.FormEvent, pub: Publication) => {
    e.preventDefault();
    setSavingPubPatch(true);
    setError(null);
    setBanner(null);
    try {
      await api.updatePublication(pub.id, {
        notes: editNotes,
        packaging_minutes: Number.parseInt(editPackagingMin, 10) || 0,
        change_reason: editChangeReason.trim() || "Manual update",
      });
      setBanner("Publication updated and new revision recorded.");
      setEditingPubId(null);
      setEditChangeReason("");
      await loadPublications();
      await loadDetail(pub.id);
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update publication.");
    } finally {
      setSavingPubPatch(false);
    }
  };

  const handleToggleArchive = async (pub: Publication) => {
    setError(null);
    setBanner(null);
    const nextStatus = pub.status === "archived" ? "active" : "archived";
    try {
      await api.updatePublication(pub.id, {
        status: nextStatus,
        change_reason: `Status set to ${nextStatus} from Project Studio`,
      });
      setBanner(`Publication ${nextStatus === "archived" ? "archived" : "restored"}.`);
      await loadPublications();
      if (expandedPubId === pub.id) {
        await loadDetail(pub.id);
      }
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update publication status.");
    }
  };

  return (
    <Card id="publications-panel" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Share2 className="h-4 w-4 text-sky-300" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-100">
              Publications &amp; Fixed-Age Snapshots (Edit v{edit.version_number})
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Track separate platform publications for Edit v{edit.version_number}. Cross-posts never
            double-count edit production hours ({edit.logged_production_hours.toFixed(2)}h).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
              className="accent-sky-400"
            />
            Show archived
          </label>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void loadPublications()}
            disabled={loading}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
          <Button
            type="button"
            size="sm"
            data-testid="toggle-create-publication"
            onClick={() => setShowCreate((v) => !v)}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            {showCreate ? "Hide Form" : "Add Publication"}
          </Button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
        >
          {error}
        </div>
      )}

      {banner && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{banner}</span>
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreatePub}
          aria-label="Create publication for this edit version"
          className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4"
        >
          <p className="text-xs font-semibold text-slate-200">
            Link New Publication to Edit v{edit.version_number}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label htmlFor="pub-platform" className="mb-1 block text-xs font-medium text-slate-300">
                Platform
              </label>
              <select
                id="pub-platform"
                name="platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as PlatformType)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              >
                <option value="youtube_shorts">YouTube Shorts</option>
                <option value="instagram_reels">Instagram Reels</option>
              </select>
            </div>
            <div>
              <label htmlFor="pub-account" className="mb-1 block text-xs font-medium text-slate-300">
                Account Label
              </label>
              <input
                id="pub-account"
                name="account_label"
                type="text"
                required
                value={accountLabel}
                onChange={(e) => setAccountLabel(e.target.value)}
                placeholder="e.g. creator_yt"
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="pub-ext-id" className="mb-1 block text-xs font-medium text-slate-300">
                External Post ID (optional)
              </label>
              <input
                id="pub-ext-id"
                name="external_post_id"
                type="text"
                value={externalPostId}
                onChange={(e) => setExternalPostId(e.target.value)}
                placeholder="Leave blank for unique manual ID"
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="pub-published-at" className="mb-1 block text-xs font-medium text-slate-300">
                Published At (ISO 8601 UTC)
              </label>
              <input
                id="pub-published-at"
                name="published_at"
                type="text"
                required
                value={publishedAt}
                onChange={(e) => setPublishedAt(e.target.value)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 font-mono"
              />
            </div>
            <div>
              <label htmlFor="pub-timezone" className="mb-1 block text-xs font-medium text-slate-300">
                Published Timezone (IANA)
              </label>
              <input
                id="pub-timezone"
                name="published_timezone"
                type="text"
                required
                value={publishedTz}
                onChange={(e) => setPublishedTz(e.target.value)}
                placeholder="UTC or Asia/Kolkata"
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="pub-packaging" className="mb-1 block text-xs font-medium text-slate-300">
                Platform Packaging Mins
              </label>
              <input
                id="pub-packaging"
                name="packaging_minutes"
                type="number"
                min={0}
                value={packagingMin}
                onChange={(e) => setPackagingMin(e.target.value)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="pub-permalink" className="mb-1 block text-xs font-medium text-slate-300">
                Permalink (optional)
              </label>
              <input
                id="pub-permalink"
                name="permalink"
                type="url"
                value={permalink}
                onChange={(e) => setPermalink(e.target.value)}
                placeholder="https://..."
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="pub-notes" className="mb-1 block text-xs font-medium text-slate-300">
                Notes (optional)
              </label>
              <input
                id="pub-notes"
                name="notes"
                type="text"
                value={pubNotes}
                onChange={(e) => setPubNotes(e.target.value)}
                placeholder="Title variation or thumbnail A/B note"
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" size="sm" disabled={submittingPub} data-testid="submit-create-publication">
              {submittingPub ? "Saving..." : "Save Publication"}
            </Button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="text-xs text-slate-400">Loading publications...</p>
      ) : publications.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-800 p-4 text-xs text-slate-400">
          No publications linked to Edit v{edit.version_number} yet. Add a manual YouTube Shorts or
          Instagram Reels publication above, or import CSV rows from Performance &amp; Imports.
        </div>
      ) : (
        <div className="space-y-3">
          {publications.map((pub) => {
            const expanded = expandedPubId === pub.id;
            return (
              <div
                key={pub.id}
                data-testid={`publication-card-${pub.platform}`}
                className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={pub.platform === "youtube_shorts" ? "accent" : "warn"}>
                        {pub.platform === "youtube_shorts" ? "YouTube Shorts" : "Instagram Reels"}
                      </Badge>
                      <span className="text-xs font-semibold text-slate-100">{pub.account_label}</span>
                      <Badge tone={pub.status === "archived" ? "neutral" : "success"}>
                        {pub.status}
                      </Badge>
                      <span className="font-mono text-[11px] text-slate-400">
                        {pub.external_post_id ? `ext:${pub.external_post_id}` : pub.manual_identity_key}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400">
                      Published {new Date(pub.published_at).toISOString().slice(0, 16).replace("T", " ")}{" "}
                      ({pub.published_timezone}) • Regime: <span className="font-mono">{pub.metric_regime}</span> •
                      Packaging: {pub.packaging_minutes}m • Snapshots: {pub.snapshot_count}
                      {pub.latest_active_snapshot && (
                        <>
                          {" "}
                          • Latest active ({pub.latest_active_snapshot.age_bucket_hours}h rev #
                          {pub.latest_active_snapshot.revision_number}):{" "}
                          <strong className="text-slate-200">
                            {pub.latest_active_snapshot.views ?? "—"} views,{" "}
                            {pub.latest_active_snapshot.likes ?? "—"} likes
                          </strong>
                        </>
                      )}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setEditingPubId((cur) => (cur === pub.id ? null : pub.id));
                        setEditNotes(pub.notes ?? "");
                        setEditPackagingMin(String(pub.packaging_minutes));
                      }}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => void handleToggleArchive(pub)}
                    >
                      {pub.status === "archived" ? "Restore" : "Archive"}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      data-testid={`manage-snapshots-${pub.id}`}
                      onClick={() => void handleToggleExpand(pub.id)}
                    >
                      <History className="h-3.5 w-3.5" aria-hidden="true" />
                      {expanded ? "Hide Snapshots" : "Snapshots & History"}
                    </Button>
                  </div>
                </div>

                {editingPubId === pub.id && (
                  <form
                    onSubmit={(e) => void handlePatchPublication(e, pub)}
                    className="mt-3 grid gap-3 rounded-lg border border-slate-800 bg-slate-900/70 p-3 sm:grid-cols-3"
                  >
                    <div>
                      <label htmlFor={`edit-pkg-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                        Packaging Minutes
                      </label>
                      <input
                        id={`edit-pkg-${pub.id}`}
                        type="number"
                        min={0}
                        value={editPackagingMin}
                        onChange={(e) => setEditPackagingMin(e.target.value)}
                        className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                      />
                    </div>
                    <div>
                      <label htmlFor={`edit-notes-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                        Notes
                      </label>
                      <input
                        id={`edit-notes-${pub.id}`}
                        type="text"
                        value={editNotes}
                        onChange={(e) => setEditNotes(e.target.value)}
                        className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                      />
                    </div>
                    <div>
                      <label htmlFor={`edit-reason-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                        Revision Reason
                      </label>
                      <div className="flex gap-2">
                        <input
                          id={`edit-reason-${pub.id}`}
                          type="text"
                          value={editChangeReason}
                          onChange={(e) => setEditChangeReason(e.target.value)}
                          placeholder="Why this changed"
                          className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                        />
                        <Button type="submit" size="sm" disabled={savingPubPatch}>
                          Save
                        </Button>
                      </div>
                    </div>
                  </form>
                )}

                {expanded && (
                  <div className="mt-4 space-y-4 border-t border-slate-800 pt-4">
                    {loadingDetail || !pubDetail || pubDetail.id !== pub.id ? (
                      <p className="text-xs text-slate-400">Loading snapshots &amp; revision history...</p>
                    ) : (
                      <>
                        <form
                      onSubmit={(e) => void handleSaveSnapshot(e, pub)}
                      aria-label={`Record or correct snapshot for ${pub.account_label}`}
                      className="space-y-3 rounded-lg border border-slate-800 bg-slate-900/50 p-3"
                    >
                      <p className="text-xs font-semibold text-slate-200">
                        Add or Correct Fixed-Age Metric Snapshot
                      </p>
                      <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-4">
                        <div>
                          <label htmlFor={`snap-bucket-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Age Bucket
                          </label>
                          <select
                            id={`snap-bucket-${pub.id}`}
                            value={ageBucket}
                            onChange={(e) => {
                              const next = Number.parseInt(e.target.value, 10);
                              setAgeBucket(next);
                              setPostAgeHours(next.toFixed(1));
                            }}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          >
                            {AGE_BUCKET_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label htmlFor={`snap-captured-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Captured At (ISO UTC)
                          </label>
                          <input
                            id={`snap-captured-${pub.id}`}
                            type="text"
                            required
                            value={capturedAt}
                            onChange={(e) => setCapturedAt(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 font-mono text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-age-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Post Age Hours
                          </label>
                          <input
                            id={`snap-age-${pub.id}`}
                            type="number"
                            step="0.1"
                            min={0}
                            required
                            value={postAgeHours}
                            onChange={(e) => setPostAgeHours(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-views-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Views
                          </label>
                          <input
                            id={`snap-views-${pub.id}`}
                            type="number"
                            min={0}
                            value={views}
                            onChange={(e) => setViews(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-likes-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Likes
                          </label>
                          <input
                            id={`snap-likes-${pub.id}`}
                            type="number"
                            min={0}
                            value={likes}
                            onChange={(e) => setLikes(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-comments-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Comments
                          </label>
                          <input
                            id={`snap-comments-${pub.id}`}
                            type="number"
                            min={0}
                            value={comments}
                            onChange={(e) => setComments(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-shares-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Shares
                          </label>
                          <input
                            id={`snap-shares-${pub.id}`}
                            type="number"
                            min={0}
                            value={shares}
                            onChange={(e) => setShares(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-followers-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Followers Gained
                          </label>
                          <input
                            id={`snap-followers-${pub.id}`}
                            type="number"
                            min={0}
                            value={followers}
                            onChange={(e) => setFollowers(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                        <div>
                          <label htmlFor={`snap-watch-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Avg Watch Duration (sec)
                          </label>
                          <input
                            id={`snap-watch-${pub.id}`}
                            type="number"
                            step="0.1"
                            min={0}
                            value={avgWatch}
                            onChange={(e) => setAvgWatch(e.target.value)}
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>

                        {pub.platform === "instagram_reels" ? (
                          <>
                            <div>
                              <label htmlFor={`snap-ig-reach-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                                IG Reach (optional)
                              </label>
                              <input
                                id={`snap-ig-reach-${pub.id}`}
                                type="number"
                                min={0}
                                value={igReach}
                                onChange={(e) => setIgReach(e.target.value)}
                                className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                              />
                            </div>
                            <div>
                              <label htmlFor={`snap-ig-saved-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                                IG Saved (optional)
                              </label>
                              <input
                                id={`snap-ig-saved-${pub.id}`}
                                type="number"
                                min={0}
                                value={igSaved}
                                onChange={(e) => setIgSaved(e.target.value)}
                                className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                              />
                            </div>
                            <div>
                              <label htmlFor={`snap-ig-skip-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                                IG Skip Rate (0..1)
                              </label>
                              <input
                                id={`snap-ig-skip-${pub.id}`}
                                type="number"
                                step="0.01"
                                min={0}
                                max={1}
                                value={igSkipRate}
                                onChange={(e) => setIgSkipRate(e.target.value)}
                                className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                              />
                            </div>
                          </>
                        ) : (
                          <>
                            <div>
                              <label htmlFor={`snap-yt-eng-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                                YT Engaged Views (optional)
                              </label>
                              <input
                                id={`snap-yt-eng-${pub.id}`}
                                type="number"
                                min={0}
                                value={ytEngaged}
                                onChange={(e) => setYtEngaged(e.target.value)}
                                className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                              />
                            </div>
                            <div>
                              <label htmlFor={`snap-yt-stay-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                                YT Stayed to Watch (%)
                              </label>
                              <input
                                id={`snap-yt-stay-${pub.id}`}
                                type="number"
                                step="0.1"
                                min={0}
                                max={100}
                                value={ytStayed}
                                onChange={(e) => setYtStayed(e.target.value)}
                                className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                              />
                            </div>
                          </>
                        )}

                        <div>
                          <label htmlFor={`snap-reason-${pub.id}`} className="mb-1 block text-[11px] text-slate-300">
                            Correction Reason (if updating)
                          </label>
                          <input
                            id={`snap-reason-${pub.id}`}
                            type="text"
                            value={correctionReason}
                            onChange={(e) => setCorrectionReason(e.target.value)}
                            placeholder="e.g. Updated final like count"
                            className="min-h-[36px] w-full rounded border border-slate-700 bg-slate-950 px-2 text-xs text-slate-100"
                          />
                        </div>
                      </div>
                      <div className="flex justify-end">
                        <Button
                          type="submit"
                          size="sm"
                          disabled={submittingSnap}
                          data-testid={`save-snapshot-${pub.id}`}
                        >
                          {submittingSnap ? "Saving Snapshot..." : "Save Snapshot"}
                        </Button>
                      </div>
                    </form>

                        <div className="space-y-3">
                        <div
                          tabIndex={0}
                          role="region"
                          aria-labelledby={`snap-history-heading-${pub.id}`}
                          className="overflow-x-auto rounded-lg border border-slate-800"
                        >
                          <h3
                            id={`snap-history-heading-${pub.id}`}
                            className="border-b border-slate-800 bg-slate-900/70 px-3 py-2 text-xs font-semibold text-slate-200"
                          >
                            Immutable Metric Snapshot History ({pubDetail.snapshots.length})
                          </h3>
                          <table className="w-full text-left text-xs">
                            <thead className="bg-slate-950 text-[11px] text-slate-400">
                              <tr>
                                <th scope="col" className="px-3 py-2">Bucket</th>
                                <th scope="col" className="px-3 py-2">Rev</th>
                                <th scope="col" className="px-3 py-2">State</th>
                                <th scope="col" className="px-3 py-2">Views</th>
                                <th scope="col" className="px-3 py-2">Likes / Comments / Shares</th>
                                <th scope="col" className="px-3 py-2">Followers / Watch</th>
                                <th scope="col" className="px-3 py-2">Reason</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-800/80 text-slate-200">
                              {pubDetail.snapshots.map((snap) => (
                                <tr key={snap.id} data-testid={`snapshot-row-rev-${snap.revision_number}`}>
                                  <td className="px-3 py-2 font-mono">{snap.age_bucket_hours}h</td>
                                  <td className="px-3 py-2 font-mono">#{snap.revision_number}</td>
                                  <td className="px-3 py-2">
                                    <Badge tone={snap.is_active ? "success" : "neutral"}>
                                      {snap.is_active ? "Active" : "Superseded"}
                                    </Badge>
                                  </td>
                                  <td className="px-3 py-2">{snap.views ?? "—"}</td>
                                  <td className="px-3 py-2">
                                    {snap.likes ?? "—"} / {snap.comments ?? "—"} / {snap.shares ?? "—"}
                                  </td>
                                  <td className="px-3 py-2">
                                    +{snap.attributed_followers_gained ?? "—"} •{" "}
                                    {snap.avg_watch_duration_sec ?? "—"}s
                                  </td>
                                  <td className="px-3 py-2 text-slate-400">
                                    {snap.correction_reason ?? snap.source}
                                  </td>
                                </tr>
                              ))}
                              {pubDetail.snapshots.length === 0 && (
                                <tr>
                                  <td colSpan={7} className="px-3 py-3 text-slate-400">
                                    No snapshots recorded yet for this publication.
                                  </td>
                                </tr>
                              )}
                            </tbody>
                          </table>
                        </div>

                        {pubDetail.revisions.length > 0 && (
                          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-[11px] text-slate-400">
                            <p className="font-semibold text-slate-300">
                              Publication Audit Revisions ({pubDetail.revisions.length})
                            </p>
                            <ul className="mt-1 space-y-1">
                              {pubDetail.revisions.map((rev) => (
                                <li key={rev.id}>
                                  <span className="font-mono text-slate-300">Rev #{rev.revision_number}</span>{" "}
                                  — {rev.change_reason ?? "Updated"} ({new Date(rev.created_at).toLocaleString()})
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                      </>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
