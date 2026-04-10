"use client";

import Link from "next/link";
import { FormEvent, startTransition, useEffect, useMemo, useState } from "react";
import { CheckCircle2, Loader2, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";

import { AppShell } from "@/components/jobfusion/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api";
import type { CandidateDocument, CandidateFact, CandidateProfile } from "@/lib/types";
import { cn } from "@/lib/utils";

const providerOptions = [
  { value: "mock", label: "Mock local generator" },
  { value: "ollama", label: "Ollama local LLM" },
  { value: "azure_foundry", label: "Microsoft Foundry deployment" },
  { value: "openai", label: "OpenAI / ChatGPT" },
  { value: "openai_compatible", label: "Other OpenAI-compatible" },
];

function detectContentType(file: File) {
  if (file.type) return file.type;
  const name = file.name.toLowerCase();
  if (name.endsWith(".pdf")) return "application/pdf";
  if (name.endsWith(".docx")) return "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  if (name.endsWith(".doc")) return "application/msword";
  return "text/plain";
}

async function fetchProfileBundle(token: string) {
  const [nextProfile, nextFacts, nextDocuments] = await Promise.all([
    api.getProfile(token),
    api.getFacts(token),
    api.getDocuments(token),
  ]);
  return { nextProfile, nextFacts, nextDocuments };
}

export function ProfileWorkspace() {
  const { ready, token } = useAuth();
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [facts, setFacts] = useState<CandidateFact[]>([]);
  const [documents, setDocuments] = useState<CandidateDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadLabel, setUploadLabel] = useState("Primary resume");

  const activeDocument = useMemo(() => documents.find((document) => document.is_active) ?? documents[0] ?? null, [documents]);
  const profileStats = useMemo(
    () => [
      { label: "Uploaded resumes", value: String(documents.length) },
      { label: "Active facts", value: String(facts.length) },
      { label: "AI provider", value: String(profile?.style_profile?.llm_provider ?? "mock") },
    ],
    [documents.length, facts.length, profile?.style_profile],
  );

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    async function loadProfile() {
      if (!token) {
        if (!cancelled) setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const { nextProfile, nextFacts, nextDocuments } = await fetchProfileBundle(token);
        if (!cancelled) {
          setProfile(nextProfile);
          setFacts(nextFacts);
          setDocuments(nextDocuments);
        }
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load profile.";
        toast.error(message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadProfile();
    return () => {
      cancelled = true;
    };
  }, [ready, token]);

  async function refreshDocuments() {
    if (!token) return;
    const { nextProfile, nextFacts, nextDocuments } = await fetchProfileBundle(token);
    setProfile(nextProfile);
    setFacts(nextFacts);
    setDocuments(nextDocuments);
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    const form = new FormData(event.currentTarget);
    try {
      const nextProfile = await api.updateProfile(token, {
        headline: String(form.get("headline") ?? ""),
        summary: String(form.get("summary") ?? ""),
        target_titles: String(form.get("target_titles") ?? "")
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        preferred_locations: String(form.get("preferred_locations") ?? "")
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        remote_preference: String(form.get("remote_preference") ?? ""),
        salary_target_min: Number(form.get("salary_target_min") || 0) || null,
        salary_target_max: Number(form.get("salary_target_max") || 0) || null,
        style_profile: {
          ...profile?.style_profile,
          llm_provider: String(form.get("llm_provider") ?? "mock"),
          llm_model: String(form.get("llm_model") ?? "").trim() || null,
        },
      });
      setProfile(nextProfile);
      toast.success("Profile updated.");
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to update profile.";
      toast.error(message);
    }
  }

  async function uploadResumes(fileList: FileList) {
    if (!token) {
      toast.error("Sign in first.");
      return;
    }
    const files = Array.from(fileList);
    if (!files.length) return;
    setUploading(true);
    try {
      for (const [index, file] of files.entries()) {
        const presign = await api.presignUpload(token, {
          filename: file.name,
          content_type: detectContentType(file),
          label: files.length === 1 ? uploadLabel : `${uploadLabel} ${index + 1}`,
        });
        const uploadResponse = await fetch(presign.put_url, {
          method: "PUT",
          headers: {
            "Content-Type": detectContentType(file),
          },
          body: await file.arrayBuffer(),
        });
        if (!uploadResponse.ok) {
          throw new Error(`Upload failed with status ${uploadResponse.status}`);
        }
        await api.completeUpload(token, presign.upload_session_id);
      }
      toast.success(files.length === 1 ? "Resume uploaded and parsed." : `${files.length} resumes uploaded and parsed.`);
      await refreshDocuments();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : error instanceof Error ? error.message : "Unable to upload the resume.";
      toast.error(message);
    } finally {
      setUploading(false);
    }
  }

  async function activateDocument(documentId: string) {
    if (!token) return;
    try {
      await api.updateDocument(token, documentId, { is_active: true });
      toast.success("Active resume updated.");
      await refreshDocuments();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to update active resume.";
      toast.error(message);
    }
  }

  async function deleteDocument(documentId: string) {
    if (!token) return;
    try {
      await api.deleteDocument(token, documentId);
      toast.success("Resume removed.");
      await refreshDocuments();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to remove the resume.";
      toast.error(message);
    }
  }

  if (!ready || loading) {
    return (
      <AppShell eyebrow="Candidate profile" title="Shape the verified facts the AI layer is allowed to use.">
        <div className="app-empty">
          <Loader2 className="size-4 animate-spin" />
          Loading profile...
        </div>
      </AppShell>
    );
  }

  if (!token) {
    return (
      <AppShell eyebrow="Candidate profile" title="Shape the verified facts the AI layer is allowed to use.">
        <div className="app-panel px-8 py-8">
          <p className="max-w-2xl text-lg leading-8 text-foreground/72">
            Sign in to create a profile, upload resumes, and give the AI system verified material to work from.
          </p>
          <Link href="/auth/sign-in" className={`${buttonVariants()} mt-6`}>
            Sign in to continue
          </Link>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell eyebrow="Candidate profile" title="Keep your profile, resume library, and AI provider settings organized in one place.">
      <section className="grid gap-4 md:grid-cols-3">
        {profileStats.map((stat) => (
          <article key={stat.label} className="app-stat">
            <p className="app-kicker">{stat.label}</p>
            <p className="mt-4 text-2xl font-semibold tracking-tight text-foreground">{stat.value}</p>
          </article>
        ))}
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
        <form onSubmit={saveProfile} className="app-panel px-6 py-6 sm:px-8 sm:py-8">
          <div className="flex flex-col gap-3 border-b border-border/70 pb-5 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="app-kicker">Profile settings</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">Candidate operating profile</h2>
            </div>
            <p className="max-w-md text-sm leading-7 text-foreground/68">
              These are the facts and preferences used to ground search, scoring, and document generation.
            </p>
          </div>

          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Headline
              <Input name="headline" defaultValue={profile?.headline ?? ""} placeholder="Data engineer with analytics and platform depth" />
            </label>
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Remote preference
              <Input name="remote_preference" defaultValue={profile?.remote_preference ?? ""} placeholder="remote, hybrid, onsite" />
            </label>
          </div>

          <label className="mt-4 block space-y-2 text-sm font-medium text-foreground">
            Summary
            <Textarea
              name="summary"
              className="min-h-36"
              defaultValue={profile?.summary ?? ""}
              placeholder="Brief summary of your strongest verified experience."
            />
          </label>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Target titles
              <Input
                name="target_titles"
                defaultValue={profile?.target_titles.join(", ") ?? ""}
                placeholder="Data Engineer, Analytics Engineer, Data Scientist"
              />
            </label>
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Preferred locations
              <Input
                name="preferred_locations"
                defaultValue={profile?.preferred_locations.join(", ") ?? ""}
                placeholder="Remote, Chicago, Dallas"
              />
            </label>
          </div>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Salary floor
              <Input name="salary_target_min" type="number" defaultValue={profile?.salary_target_min ?? ""} />
            </label>
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Salary target
              <Input name="salary_target_max" type="number" defaultValue={profile?.salary_target_max ?? ""} />
            </label>
          </div>

          <Separator className="my-6" />

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block space-y-2 text-sm font-medium text-foreground">
              AI provider
              <select
                name="llm_provider"
                defaultValue={String(profile?.style_profile?.llm_provider ?? "mock")}
                className="app-field"
              >
                {providerOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Model override
              <Input
                name="llm_model"
                defaultValue={String(profile?.style_profile?.llm_model ?? "")}
                placeholder="gemma3:12b or gpt-4.1-mini"
              />
            </label>
          </div>

          <div className="mt-6">
            <Button size="lg" type="submit" className="rounded-2xl">
              Save profile
            </Button>
          </div>
        </form>

        <aside className="app-panel-dark px-5 py-5 xl:sticky xl:top-28 xl:h-fit">
          <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
            <p className="app-kicker text-slate-300">Current provider</p>
            <p className="mt-3 text-base font-medium text-white">{String(profile?.style_profile?.llm_provider ?? "mock")}</p>
            <p className="mt-2 text-sm leading-7 text-slate-300">
              Use `ollama` for local models, `azure_foundry` for Microsoft-hosted deployments, `openai` for ChatGPT, or
              `openai_compatible` for LM Studio and similar servers.
            </p>
          </div>

          <div className="mt-5 rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="app-kicker text-slate-300">Resume library</p>
                <p className="mt-2 text-sm leading-7 text-slate-300">Upload multiple resumes, keep one active, and switch them as needed during tailoring.</p>
              </div>
              {activeDocument ? <Badge className="border-0 bg-white/12 text-white">Active ready</Badge> : null}
            </div>

            <label className="mt-4 block space-y-2 text-sm font-medium text-white">
              Upload label
              <Input
                className="border-white/10 bg-white/6 text-white"
                value={uploadLabel}
                onChange={(event) => startTransition(() => setUploadLabel(event.target.value))}
                placeholder="Backend-focused resume"
              />
            </label>

            <label className="mt-4 flex cursor-pointer flex-col items-center justify-center gap-3 rounded-3xl border border-dashed border-white/15 bg-white/5 px-5 py-8 text-center transition hover:bg-white/8">
              <div className="flex size-11 items-center justify-center rounded-2xl bg-white/10">
                <Upload className="size-5 text-white" />
              </div>
              <div>
                <p className="text-sm font-medium text-white">{uploading ? "Uploading..." : "Choose one or more resumes"}</p>
                <p className="mt-1 text-xs text-slate-400">PDF, DOC, DOCX, and TXT are supported.</p>
              </div>
              <input
                className="hidden"
                type="file"
                multiple
                accept=".txt,.pdf,.doc,.docx"
                onChange={(event) => {
                  const files = event.target.files;
                  if (files?.length) {
                    void uploadResumes(files);
                  }
                  event.currentTarget.value = "";
                }}
              />
            </label>
          </div>

          <div className="mt-5 space-y-3">
            <p className="app-kicker text-slate-300">Uploaded resumes</p>
            {documents.length ? (
              documents.map((document) => (
                <div key={document.id} className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate text-base font-medium text-white">{document.label ?? document.filename}</p>
                      <p className="mt-1 text-xs uppercase tracking-[0.18em] text-slate-400">{document.mime_type}</p>
                    </div>
                    {document.is_active ? (
                      <Badge className="border-0 bg-[#c8e3da] text-[#14543f]">
                        <CheckCircle2 className="mr-1 size-3.5" />
                        Active
                      </Badge>
                    ) : null}
                  </div>

                  <p className="mt-3 text-xs text-slate-400">{new Date(document.created_at).toLocaleString()}</p>

                  <div className="mt-4 flex flex-wrap gap-2">
                    {!document.is_active ? (
                      <Button size="sm" className="rounded-full" onClick={() => void activateDocument(document.id)}>
                        Use for tailoring
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="outline"
                        className="rounded-full border-white/15 bg-white/6 text-white hover:bg-white/10"
                        onClick={() => void activateDocument(document.id)}
                      >
                        Keep active
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      className={cn("rounded-full text-slate-200 hover:bg-white/10 hover:text-white")}
                      onClick={() => void deleteDocument(document.id)}
                    >
                      <Trash2 className="mr-2 size-4" />
                      Delete
                    </Button>
                  </div>
                </div>
              ))
            ) : (
              <div className="app-empty border-white/10 bg-white/6 text-slate-300">No resume uploaded yet.</div>
            )}
          </div>

          <Separator className="my-5 bg-white/10" />

          <div className="space-y-3">
            <p className="app-kicker text-slate-300">Active facts</p>
            {activeDocument ? (
              <p className="text-sm leading-7 text-slate-300">
                Tailoring currently uses <span className="font-medium text-white">{activeDocument.label ?? activeDocument.filename}</span>.
              </p>
            ) : null}
            <div className="flex flex-wrap gap-2">
              {facts.slice(0, 12).map((fact) => (
                <span key={fact.id} className="app-chip border-white/10 bg-white/10 text-white">
                  {fact.subject ?? fact.value_text ?? fact.fact_type}
                </span>
              ))}
            </div>
          </div>
        </aside>
      </section>
    </AppShell>
  );
}
