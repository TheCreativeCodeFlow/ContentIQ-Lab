"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Download, FileSpreadsheet, Trash2, UploadCloud } from "lucide-react";
import {
  api,
  ApiError,
  type CsvCommitResponse,
  type CsvSourceFormat,
  type CsvValidationResponse,
  type ImportBatchSummary,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const MAPPABLE_FIELDS = [
  "edit_version_id",
  "project_slug",
  "platform",
  "account_label",
  "external_post_id",
  "published_at",
  "captured_at",
  "age_bucket_hours",
  "views",
  "likes",
  "comments",
  "shares",
  "attributed_followers_gained",
  "avg_watch_duration_sec",
] as const;

export function CsvImporterCard({ onImported }: { onImported?: () => void }) {
  const [sourceFormat, setSourceFormat] = useState<CsvSourceFormat>("canonical_csv");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [csvText, setCsvText] = useState("");
  const [showMappingEditor, setShowMappingEditor] = useState(false);
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>({});

  const [validating, setValidating] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [preview, setPreview] = useState<CsvValidationResponse | null>(null);
  const [commitReceipt, setCommitReceipt] = useState<CsvCommitResponse | null>(null);
  const [batches, setBatches] = useState<ImportBatchSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadBatches = useCallback(async () => {
    try {
      const res = await api.listImportBatches();
      setBatches(Array.isArray(res) ? res : []);
    } catch {
      // Non-fatal history fetch
    }
  }, []);

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  const cleanMapping = useMemo(() => {
    const out: Record<string, string> = {};
    for (const [k, v] of Object.entries(columnMapping)) {
      if (v.trim()) out[k] = v.trim();
    }
    return out;
  }, [columnMapping]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setSelectedFile(file);
    setPreview(null);
    setCommitReceipt(null);
    setError(null);
  };

  const handleValidate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile && !csvText.trim()) {
      setError("Select a .csv file or paste CSV content before running dry-run validation.");
      return;
    }
    setValidating(true);
    setError(null);
    setCommitReceipt(null);
    try {
      const res = await api.validateCsvImport({
        source_format: sourceFormat,
        file: selectedFile,
        csv_text: selectedFile ? undefined : csvText,
        column_mapping: Object.keys(cleanMapping).length > 0 ? cleanMapping : undefined,
      });
      setPreview(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Dry-run CSV validation failed.");
    } finally {
      setValidating(false);
    }
  };

  const handleCommit = async () => {
    if (!preview) return;
    setCommitting(true);
    setError(null);
    try {
      const res = await api.commitCsvImport(
        {
          validation_token: preview.validation_token,
          expected_file_sha256: preview.file_sha256,
          expected_mapping_sha256: preview.mapping_sha256,
        },
        `ui-csv-${preview.validation_token}`,
      );
      setCommitReceipt(res);
      setPreview(null);
      await loadBatches();
      onImported?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to commit validated CSV rows.");
    } finally {
      setCommitting(false);
    }
  };

  const handleCancelPreview = async () => {
    if (!preview) return;
    setError(null);
    try {
      await api.cancelCsvPreview(preview.validation_token);
      setPreview(null);
      await loadBatches();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to discard preview.");
    }
  };

  const hasChangesToCommit =
    preview !== null &&
    preview.rejected_count === 0 &&
    preview.missing_required_mappings.length === 0 &&
    preview.insert_count + preview.superseding_count + preview.duplicate_count > 0;

  return (
    <Card id="csv-importer" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-sky-300" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-100">
              CSV Dry-Run Importer &amp; Mapping
            </h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Zero rows touch PostgreSQL until dry-run validation reports zero rejected rows and you
            explicitly confirm the preview.
          </p>
        </div>

        <a
          href={api.csvTemplateUrl()}
          download="contentiq-metrics-template.csv"
          className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <Download className="h-3.5 w-3.5" aria-hidden="true" />
          Download Canonical CSV Template
        </a>
      </div>

      {(sourceFormat === "youtube_studio_csv" || sourceFormat === "meta_business_csv") && (
        <div
          role="note"
          className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Native platform preset <strong>{sourceFormat}</strong> has not been tested against a
            real exported account file here (<code className="font-mono">native_template_verified: false</code>).
            Verify headers in the Column Mapping editor below or use our neutral canonical CSV template.
          </span>
        </div>
      )}

      <form onSubmit={handleValidate} aria-label="CSV validation form" className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="csv-source-format" className="mb-1 block text-xs font-medium text-slate-300">
              CSV Source Format
            </label>
            <select
              id="csv-source-format"
              name="source_format"
              value={sourceFormat}
              onChange={(e) => {
                setSourceFormat(e.target.value as CsvSourceFormat);
                setPreview(null);
              }}
              className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
            >
              <option value="canonical_csv">Canonical ContentIQ CSV (Verified)</option>
              <option value="generic_csv">Generic CSV (Custom Mapping)</option>
              <option value="youtube_studio_csv">YouTube Studio CSV (Experimental)</option>
              <option value="meta_business_csv">Meta Business Suite CSV (Experimental)</option>
            </select>
          </div>

          <div>
            <label htmlFor="csv-file-input" className="mb-1 block text-xs font-medium text-slate-300">
              Upload CSV File (UTF-8 / BOM supported, max 5 MiB)
            </label>
            <input
              id="csv-file-input"
              data-testid="csv-file-input"
              type="file"
              accept=".csv,text/csv"
              onChange={handleFileChange}
              className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 file:mr-3 file:rounded file:border-0 file:bg-slate-800 file:px-2.5 file:py-1 file:text-xs file:text-slate-100"
            />
          </div>
        </div>

        <div>
          <label htmlFor="csv-paste-text" className="mb-1 block text-xs font-medium text-slate-300">
            Or Paste CSV Content Directly (ignored if a file above is selected)
          </label>
          <textarea
            id="csv-paste-text"
            data-testid="csv-paste-textarea"
            rows={4}
            value={csvText}
            onChange={(e) => {
              setCsvText(e.target.value);
              if (!selectedFile) {
                setPreview(null);
                setCommitReceipt(null);
              }
            }}
            placeholder="edit_version_id,platform,published_at,captured_at,age_bucket_hours,views,likes,comments,shares,attributed_followers_gained,avg_watch_duration_sec"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-200"
          />
        </div>

        <div className="space-y-2">
          <button
            type="button"
            onClick={() => setShowMappingEditor((v) => !v)}
            className="text-xs font-medium text-sky-300 hover:text-sky-200 underline underline-offset-4"
          >
            {showMappingEditor ? "Hide Custom Column Mapping Overrides" : "Configure Custom Column Mapping Overrides"}
          </button>

          {showMappingEditor && (
            <div className="grid gap-2 rounded-lg border border-slate-800 bg-slate-950/70 p-3 sm:grid-cols-3 lg:grid-cols-4">
              {MAPPABLE_FIELDS.map((field) => (
                <div key={field}>
                  <label htmlFor={`map-${field}`} className="mb-1 block font-mono text-[11px] text-slate-400">
                    {field}
                  </label>
                  <input
                    id={`map-${field}`}
                    type="text"
                    value={columnMapping[field] ?? ""}
                    onChange={(e) => {
                      setColumnMapping((prev) => ({ ...prev, [field]: e.target.value }));
                      setPreview(null);
                    }}
                    placeholder="Auto-match alias"
                    className="min-h-[34px] w-full rounded border border-slate-700 bg-slate-900 px-2 text-xs text-slate-100"
                  />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2">
          {selectedFile && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setSelectedFile(null);
                setPreview(null);
              }}
            >
              Clear File
            </Button>
          )}
          <Button type="submit" size="sm" disabled={validating} data-testid="csv-validate-btn">
            <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
            {validating ? "Validating CSV..." : "Run Dry-Run Validation"}
          </Button>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          data-testid="csv-error-banner"
          className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
        >
          {error}
        </div>
      )}

      {commitReceipt && (
        <div
          role="status"
          aria-live="polite"
          data-testid="csv-commit-receipt"
          className="space-y-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs text-emerald-100"
        >
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-300" aria-hidden="true" />
            <span>CSV Import Committed ({commitReceipt.deduplicated ? "Idempotent Replay" : "Committed"})</span>
          </div>
          <p className="text-emerald-200/90">
            Publications created: <strong>{commitReceipt.publications_created}</strong> • Inserted:{" "}
            <strong>{commitReceipt.rows_inserted}</strong> • Superseded:{" "}
            <strong>{commitReceipt.rows_superseded}</strong> • Duplicate skipped:{" "}
            <strong>{commitReceipt.rows_skipped_dup}</strong>
          </p>
        </div>
      )}

      {preview && (
        <div
          data-testid="csv-dry-run-preview"
          className="space-y-3 rounded-xl border border-slate-700 bg-slate-950/80 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-slate-100">Dry-Run Preview</span>
              <Badge tone="neutral">Total: {preview.rows_total}</Badge>
              <Badge tone="success">Inserts: {preview.insert_count}</Badge>
              <Badge tone="accent">Supersedes: {preview.superseding_count}</Badge>
              <Badge tone="neutral">Duplicates: {preview.duplicate_count}</Badge>
              <Badge tone={preview.rejected_count > 0 ? "danger" : "success"}>
                Rejected: {preview.rejected_count}
              </Badge>
            </div>
            <span className="font-mono text-[11px] text-slate-400">
              SHA {preview.file_sha256.slice(0, 12)}
            </span>
          </div>

          {preview.warnings.length > 0 && (
            <ul className="space-y-1 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
              {preview.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          )}

          {preview.missing_required_mappings.length > 0 && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
              Missing required mapped fields: {preview.missing_required_mappings.join(", ")}
            </div>
          )}

          <div
            tabIndex={0}
            role="region"
            aria-label="Dry-run row validation details"
            className="max-h-[280px] overflow-auto rounded-lg border border-slate-800"
          >
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
                <tr>
                  <th scope="col" className="px-3 py-2">Row</th>
                  <th scope="col" className="px-3 py-2">Status</th>
                  <th scope="col" className="px-3 py-2">Publication Key</th>
                  <th scope="col" className="px-3 py-2">Bucket</th>
                  <th scope="col" className="px-3 py-2">Errors / Warnings</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 text-slate-200">
                {preview.rows.map((r) => (
                  <tr key={r.row_number} data-testid={`csv-preview-row-${r.row_number}`}>
                    <td className="px-3 py-2 font-mono">{r.row_number}</td>
                    <td className="px-3 py-2">
                      <Badge
                        tone={
                          r.status === "rejected"
                            ? "danger"
                            : r.status === "duplicate"
                              ? "neutral"
                              : r.status === "valid_supersede"
                                ? "accent"
                                : "success"
                        }
                      >
                        {r.status}
                      </Badge>
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px]">{r.publication_key ?? "—"}</td>
                    <td className="px-3 py-2 font-mono">
                      {r.age_bucket_hours ? `${r.age_bucket_hours}h` : "—"}
                    </td>
                    <td className="px-3 py-2 text-[11px]">
                      {r.errors.length > 0 ? (
                        <span className="text-rose-300">{r.errors.join(" | ")}</span>
                      ) : r.warnings.length > 0 ? (
                        <span className="text-amber-300">{r.warnings.join(" | ")}</span>
                      ) : (
                        <span className="text-emerald-300">Ready</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <p className="text-[11px] text-slate-400">
              {preview.rejected_count > 0
                ? "Commit disabled: fix rejected rows in your CSV and re-run dry-run validation. Zero database writes occurred."
                : "Checksum and mapping verified. Confirm below to commit transactionally."}
            </p>
            <div className="flex items-center gap-2">
              <Button type="button" variant="secondary" size="sm" onClick={() => void handleCancelPreview()}>
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Discard Preview
              </Button>
              <Button
                type="button"
                size="sm"
                data-testid="csv-commit-btn"
                disabled={!hasChangesToCommit || committing}
                onClick={() => void handleCommit()}
              >
                {committing ? "Committing..." : "Confirm & Commit Import"}
              </Button>
            </div>
          </div>
        </div>
      )}

      {batches.length > 0 && (
        <div className="space-y-2 border-t border-slate-800 pt-3">
          <h3 className="text-xs font-semibold text-slate-300">Recent Import Batches</h3>
          <div className="space-y-1.5">
            {batches.slice(0, 5).map((b) => (
              <div
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-[11px] text-slate-300"
              >
                <div className="flex items-center gap-2">
                  <Badge
                    tone={
                      b.status === "committed"
                        ? "success"
                        : b.status === "cancelled" || b.status === "expired"
                          ? "neutral"
                          : "accent"
                    }
                  >
                    {b.status}
                  </Badge>
                  <span className="font-mono text-slate-200">{b.filename ?? b.source_format}</span>
                </div>
                <span className="text-slate-400">
                  +{b.rows_inserted} ins / {b.rows_superseded} sup / {b.rows_skipped_dup} dup /{" "}
                  {b.rows_rejected} rej
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
