"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Download, Loader2, WandSparkles } from "lucide-react";
import { toast } from "sonner";

import { AppShell } from "@/components/jobfusion/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api";
import type { AsyncTask, CandidateDocument, JobDetail, JobSummary, MatchResult } from "@/lib/types";

function formatSalary(job: JobDetail) {
  if (job.salary_min == null && job.salary_max == null) return "Compensation not listed";
  const formatter = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: job.salary_currency ?? "USD",
    maximumFractionDigits: 0,
  });
  if (job.salary_min != null && job.salary_max != null) {
    return `${formatter.format(job.salary_min)} - ${formatter.format(job.salary_max)}`;
  }
  return formatter.format(job.salary_max ?? job.salary_min ?? 0);
}

export function JobDetailWorkspace({ jobId }: { jobId: string }) {
  const { ready, token } = useAuth();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [similar, setSimilar] = useState<JobSummary[]>([]);
  const [match, setMatch] = useState<MatchResult | null>(null);
  const [task, setTask] = useState<AsyncTask | null>(null);
  const [loading, setLoading] = useState(true);
  const [applicationNotes, setApplicationNotes] = useState("");
  const [reminderAt, setReminderAt] = useState("");
  const [documents, setDocuments] = useState<CandidateDocument[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState("");

  function renderResumeDraft(currentTask: AsyncTask) {
    const output = currentTask.output_json ?? {};
    const bullets = Array.isArray(output.bullets) ? (output.bullets as string[]) : [];
    return [
      String(output.summary ?? "Tailored resume draft"),
      "",
      "Selected achievements",
      ...bullets.map((bullet) => `- ${bullet}`),
      "",
      "Warnings",
      ...((Array.isArray(output.warnings) ? (output.warnings as string[]) : []).map((warning) => `- ${warning}`)),
    ].join("\n");
  }

  function downloadDraft(filename: string, content: string) {
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  useEffect(() => {
    let cancelled = false;
    async function loadJob() {
      setLoading(true);
      try {
        const [detail, similarJobs] = await Promise.all([api.getJob(jobId), api.similarJobs(jobId)]);
        if (!cancelled) {
          setJob(detail);
          setSimilar(similarJobs);
        }
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load this role.";
        toast.error(message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadJob();
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    void api
      .getDocuments(token)
      .then((nextDocuments) => {
        if (cancelled) return;
        setDocuments(nextDocuments);
        const active = nextDocuments.find((document) => document.is_active) ?? nextDocuments[0] ?? null;
        setSelectedDocumentId(active?.id ?? "");
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (!task || task.status === "completed" || task.status === "failed" || !token) return;
    const interval = window.setInterval(() => {
      void api
        .getTask(token, task.id)
        .then((nextTask) => {
          setTask(nextTask);
          if (nextTask.status === "completed") {
            toast.success("AI draft ready.");
          }
          if (nextTask.status === "failed") {
            toast.error(nextTask.error_text ?? "Task failed.");
          }
        })
        .catch(() => undefined);
    }, 1500);
    return () => window.clearInterval(interval);
  }, [task, token]);

  async function runMatch() {
    if (!token) {
      toast.error("Sign in to score role fit.");
      return;
    }
    try {
      setMatch(await api.matchJob(token, jobId));
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to score this role.";
      toast.error(message);
    }
  }

  async function generateResume() {
    if (!token) {
      toast.error("Sign in and upload a resume first.");
      return;
    }
    try {
      const profile = await api.getProfile(token);
      const response = await api.tailorResume(token, {
        profile_id: profile.id,
        job_id: jobId,
        document_id: selectedDocumentId || undefined,
        style: "confident",
        target_length: "one_page",
      });
      const nextTask = await api.getTask(token, response.task_id);
      setTask(nextTask);
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to tailor the resume.";
      toast.error(message);
    }
  }

  async function generateCoverLetter() {
    if (!token) {
      toast.error("Sign in and upload a resume first.");
      return;
    }
    try {
      const profile = await api.getProfile(token);
      const response = await api.generateCoverLetter(token, {
        profile_id: profile.id,
        job_id: jobId,
        document_id: selectedDocumentId || undefined,
        tone: "concise",
      });
      const nextTask = await api.getTask(token, response.task_id);
      setTask(nextTask);
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to generate the cover letter.";
      toast.error(message);
    }
  }

  async function createApplication() {
    if (!token) {
      toast.error("Sign in to create an application record.");
      return;
    }
    try {
      await api.createApplication(token, {
        job_id: jobId,
        status: "saved",
        notes: applicationNotes,
        reminder_at: reminderAt ? new Date(reminderAt).toISOString() : undefined,
      });
      toast.success("Added to application tracker.");
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to create application.";
      toast.error(message);
    }
  }

  return (
    <AppShell eyebrow="Role detail" title={job?.title ?? "Inspect a role and turn it into a grounded application plan."}>
      {loading || !job ? (
        <div className="app-empty">
          <Loader2 className="size-4 animate-spin" />
          Loading role detail...
        </div>
      ) : (
        <section className="grid gap-6 xl:grid-cols-[minmax(0,1.1fr)_380px]">
          <section className="app-panel px-6 py-6 sm:px-8 sm:py-8">
            <div className="flex flex-wrap gap-2">
              <Badge variant="secondary">{job.company_name}</Badge>
              <Badge variant="secondary">{job.remote_type ?? "unknown"}</Badge>
              <Badge variant="secondary">{job.employment_type ?? "full_time"}</Badge>
              {job.experience_level ? <Badge variant="outline">{job.experience_level}</Badge> : null}
            </div>

            <div className="mt-5 grid gap-4 md:grid-cols-3">
              <div className="rounded-3xl border border-border/70 bg-background/72 px-4 py-4">
                <p className="app-kicker">Location</p>
                <p className="mt-2 text-sm font-medium text-foreground">{job.location_text ?? "Location flexible"}</p>
              </div>
              <div className="rounded-3xl border border-border/70 bg-background/72 px-4 py-4">
                <p className="app-kicker">Compensation</p>
                <p className="mt-2 text-sm font-medium text-foreground">{formatSalary(job)}</p>
              </div>
              <div className="rounded-3xl border border-border/70 bg-background/72 px-4 py-4">
                <p className="app-kicker">Posted</p>
                <p className="mt-2 text-sm font-medium text-foreground">
                  {job.posted_at ? new Date(job.posted_at).toLocaleDateString() : "Recent"}
                </p>
              </div>
            </div>

            <div className="mt-6 rounded-[2rem] border border-border/70 bg-white/72 px-5 py-5">
              <p className="app-kicker">Description</p>
              <p className="mt-4 text-base leading-8 text-foreground/78">
                {job.description_clean ?? job.description_raw ?? "Description unavailable."}
              </p>
            </div>

            {job.skills.length ? (
              <div className="mt-5 flex flex-wrap gap-2">
                {job.skills.map((skill) => (
                  <span key={skill} className="app-chip">
                    {skill}
                  </span>
                ))}
              </div>
            ) : null}

            <Separator className="my-6" />

            <div className="grid gap-5 lg:grid-cols-2">
              <div className="rounded-[2rem] border border-border/70 bg-background/72 px-5 py-5">
                <p className="app-kicker">Match fit</p>
                <p className="mt-3 text-sm leading-7 text-foreground/70">
                  Score the role against uploaded profile facts before tailoring documents.
                </p>
                <Button className="mt-4 rounded-2xl" onClick={() => void runMatch()}>
                  <WandSparkles className="mr-2 size-4" />
                  Run match
                </Button>
                {match ? (
                  <div className="mt-4 space-y-3 text-sm text-foreground/72">
                    <p>Overall match: {Math.round(match.overall_match * 100)}%</p>
                    <p>Required coverage: {Math.round(match.required_skill_coverage * 100)}%</p>
                    <ul className="list-disc pl-5">
                      {match.warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>

              <div className="rounded-[2rem] border border-border/70 bg-background/72 px-5 py-5">
                <p className="app-kicker">Application log</p>
                <Textarea
                  className="mt-4 min-h-32"
                  placeholder="Add notes before creating an application entry."
                  value={applicationNotes}
                  onChange={(event) => setApplicationNotes(event.target.value)}
                />
                <input
                  className="mt-4 w-full rounded-2xl border border-border/70 bg-background px-3 py-3 text-sm text-foreground"
                  type="datetime-local"
                  value={reminderAt}
                  onChange={(event) => setReminderAt(event.target.value)}
                />
                <Button className="mt-4 rounded-2xl" variant="outline" onClick={() => void createApplication()}>
                  Create tracker entry
                </Button>
                <p className="mt-3 text-sm leading-7 text-foreground/68">
                  Create the tracker entry first if you want generated resume and cover-letter versions attached to this job automatically.
                </p>
              </div>
            </div>

            <Separator className="my-6" />

            <div>
              <p className="app-kicker">Related roles</p>
              <div className="mt-4 grid gap-3">
                {similar.map((item) => (
                  <Link
                    key={item.id}
                    href={`/jobs/${item.id}`}
                    className="rounded-3xl border border-border/70 bg-white/76 px-4 py-4 transition hover:border-primary/25 hover:bg-white"
                  >
                    <p className="text-base font-semibold text-foreground">{item.title}</p>
                    <p className="mt-1 text-sm text-foreground/68">{item.company_name}</p>
                  </Link>
                ))}
              </div>
            </div>
          </section>

          <aside className="app-panel-dark px-5 py-5 xl:sticky xl:top-28 xl:h-fit">
            <div>
              <p className="app-kicker text-slate-300">AI drafting</p>
              <h2 className="mt-2 text-2xl font-semibold text-white">Generate grounded application materials.</h2>
            </div>

            <div className="mt-5 rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
              <p className="app-kicker text-slate-300">Resume source</p>
              <select
                className="mt-3 w-full rounded-2xl border border-white/10 bg-white/6 px-3 py-3 text-sm text-white"
                value={selectedDocumentId}
                onChange={(event) => setSelectedDocumentId(event.target.value)}
              >
                {documents.length ? (
                  documents.map((document) => (
                    <option key={document.id} value={document.id}>
                      {document.label ?? document.filename}
                      {document.is_active ? " (active)" : ""}
                    </option>
                  ))
                ) : (
                  <option value="">Upload a resume first</option>
                )}
              </select>
            </div>

            <div className="mt-5 grid gap-3">
              <Button size="lg" className="rounded-2xl" onClick={() => void generateResume()}>
                Tailor resume
              </Button>
              <Button
                size="lg"
                variant="outline"
                className="rounded-2xl border-white/15 bg-white/6 text-white hover:bg-white/10"
                onClick={() => void generateCoverLetter()}
              >
                Generate cover letter
              </Button>
            </div>

            <Separator className="my-5 bg-white/10" />

            {!ready || !token ? (
              <div className="app-empty border-white/10 bg-white/6 text-slate-300">
                Sign in and upload a resume on the profile page to unlock AI drafting and application tracking.
              </div>
            ) : task ? (
              <div className="space-y-4 text-sm leading-7 text-slate-200">
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-300">Task status</p>
                  <p className="mt-2 text-base font-medium text-white">{task.status}</p>
                  {task.status === "running" || task.status === "queued" ? (
                    <p className="mt-3 text-sm text-slate-300">
                      Draft generation is in progress. This panel refreshes automatically when the tailored output is ready.
                    </p>
                  ) : null}
                </div>

                {task.output_json?.summary ? (
                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <p className="app-kicker text-slate-300">Tailored summary</p>
                    <p className="mt-3 whitespace-pre-wrap text-sm font-medium text-white">{String(task.output_json.summary)}</p>
                  </div>
                ) : null}

                {Array.isArray(task.output_json?.bullets) ? (
                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <p className="app-kicker text-slate-300">Resume bullets</p>
                    <ul className="mt-3 list-disc space-y-2 pl-5 text-slate-200">
                      {(task.output_json.bullets as string[]).map((bullet) => (
                        <li key={bullet}>{bullet}</li>
                      ))}
                    </ul>
                    <Button
                      className="mt-4 rounded-2xl"
                      variant="outline"
                      onClick={() =>
                        downloadDraft(
                          `${job.title.replaceAll(/[^a-z0-9]+/gi, "-").toLowerCase()}-tailored-resume.txt`,
                          renderResumeDraft(task),
                        )
                      }
                    >
                      <Download className="mr-2 size-4" />
                      Download tailored resume
                    </Button>
                  </div>
                ) : null}

                {typeof task.output_json?.cover_letter === "string" ? (
                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <p className="app-kicker text-slate-300">Cover letter draft</p>
                    <pre className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-200">
                      {task.output_json.cover_letter}
                    </pre>
                    <Button
                      className="mt-4 rounded-2xl"
                      variant="outline"
                      onClick={() =>
                        downloadDraft(
                          `${job.title.replaceAll(/[^a-z0-9]+/gi, "-").toLowerCase()}-cover-letter.txt`,
                          String(task.output_json?.cover_letter ?? ""),
                        )
                      }
                    >
                      <Download className="mr-2 size-4" />
                      Download cover letter
                    </Button>
                  </div>
                ) : null}

                {Array.isArray(task.output_json?.warnings) ? (
                  <div className="rounded-3xl border border-[#f5c5b8]/20 bg-[#f5c5b8]/10 px-4 py-4 text-[#f7ddd4]">
                    <p className="app-kicker text-[#f7ddd4]">Grounding warnings</p>
                    <ul className="mt-3 list-disc space-y-2 pl-5">
                      {(task.output_json.warnings as string[]).map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {task.error_text ? <p className="text-[#f5c5b8]">{task.error_text}</p> : null}
              </div>
            ) : (
              <div className="app-empty border-white/10 bg-white/6 text-slate-300">
                Resume and cover letter drafts appear here once you kick off a task.
              </div>
            )}
          </aside>
        </section>
      )}
    </AppShell>
  );
}
