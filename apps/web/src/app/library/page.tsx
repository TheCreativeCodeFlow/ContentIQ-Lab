"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, FolderPlus, Search } from "lucide-react";
import { api, ApiError, type LanguageCode, type Project } from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function ContentLibraryPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [title, setTitle] = useState("");
  const [topicTag, setTopicTag] = useState("ai_project_demo");
  const [language, setLanguage] = useState<LanguageCode>("hinglish");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listProjects("personal");
      setProjects(res.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!title.trim()) {
      setError("Project title is required.");
      return;
    }
    setCreating(true);
    try {
      const created = await api.createProject({
        title: title.trim(),
        topic_tag: topicTag.trim() || "general",
        primary_language: language,
        description: description.trim() || null,
      });
      setProjects((prev) => [created, ...prev]);
      setTitle("");
      setDescription("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create project.");
    } finally {
      setCreating(false);
    }
  }

  const filtered = projects.filter(
    (p) =>
      p.title.toLowerCase().includes(search.toLowerCase()) ||
      p.topic_tag.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">Content Library</h1>
        <p className="mt-1 text-sm text-slate-400">
          Organize content concepts, edit iterations (v1, v2), and local exports cleanly.
        </p>
      </div>

      <Card className="space-y-4">
        <h2 className="flex items-center gap-2 text-base font-semibold text-slate-50">
          <FolderPlus className="h-4 w-4 text-sky-400" aria-hidden="true" />
          Create Content Project
        </h2>
        <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-12">
          <div className="sm:col-span-5">
            <label htmlFor="proj-title" className="mb-1 block text-xs font-medium text-slate-300">
              Project Title
            </label>
            <input
              id="proj-title"
              type="text"
              required
              value={title}
              onChange={(ev) => setTitle(ev.target.value)}
              placeholder="e.g. Local RAG CLI Demo"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500"
            />
          </div>
          <div className="sm:col-span-3">
            <label htmlFor="proj-topic" className="mb-1 block text-xs font-medium text-slate-300">
              Topic Tag
            </label>
            <input
              id="proj-topic"
              type="text"
              required
              value={topicTag}
              onChange={(ev) => setTopicTag(ev.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
            />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="proj-lang" className="mb-1 block text-xs font-medium text-slate-300">
              Language
            </label>
            <select
              id="proj-lang"
              value={language}
              onChange={(ev) => setLanguage(ev.target.value as LanguageCode)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
            >
              <option value="en">English</option>
              <option value="hi">Hindi</option>
              <option value="hinglish">Hinglish</option>
            </select>
          </div>
          <div className="flex items-end sm:col-span-2">
            <Button type="submit" disabled={creating} className="w-full">
              {creating ? "Creating..." : "Create"}
            </Button>
          </div>
          <div className="sm:col-span-12">
            <label htmlFor="proj-desc" className="mb-1 block text-xs font-medium text-slate-300">
              Description / Goal Note (optional)
            </label>
            <input
              id="proj-desc"
              type="text"
              value={description}
              onChange={(ev) => setDescription(ev.target.value)}
              placeholder="Hook hypothesis or target takeaway for this short"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500"
            />
          </div>
        </form>
        {error && (
          <p role="alert" className="text-xs text-rose-300">
            {error}
          </p>
        )}
      </Card>

      <div className="flex items-center justify-between gap-4">
        <div className="relative w-full max-w-sm">
          <Search
            className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-500"
            aria-hidden="true"
          />
          <label htmlFor="library-search" className="sr-only">
            Filter projects by title or topic
          </label>
          <input
            id="library-search"
            type="search"
            value={search}
            onChange={(ev) => setSearch(ev.target.value)}
            placeholder="Filter by title or topic..."
            className="w-full rounded-lg border border-slate-800 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-500"
          />
        </div>
        <span className="text-xs text-slate-400">{filtered.length} project(s)</span>
      </div>

      {loading ? (
        <Card className="text-sm text-slate-400">Loading projects...</Card>
      ) : filtered.length === 0 ? (
        <Card className="border-dashed text-center text-sm text-slate-400">
          No matching content projects found. Create your first project above.
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {filtered.map((proj) => (
            <Card key={proj.id} className="flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-base font-semibold text-slate-50">{proj.title}</h3>
                  <Badge tone="neutral">{proj.primary_language}</Badge>
                </div>
                <p className="text-xs text-slate-400">
                  Topic: <span className="font-mono text-slate-300">{proj.topic_tag}</span>
                </p>
                {proj.description && (
                  <p className="line-clamp-2 text-xs text-slate-300">{proj.description}</p>
                )}
              </div>
              <div className="flex items-center justify-between border-t border-slate-800 pt-3 text-xs text-slate-300">
                <span>
                  {proj.edit_count} edit(s) • {proj.imported_video_count} video(s) •{" "}
                  {proj.total_production_hours.toFixed(2)}h
                </span>
                <Link
                  href={`/projects/${proj.id}`}
                  className="inline-flex items-center gap-1 font-semibold text-sky-300 hover:text-sky-200"
                >
                  Open <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
