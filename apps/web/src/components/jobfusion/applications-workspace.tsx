"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { CalendarClock, FileText, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { AppShell } from "@/components/jobfusion/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api";
import type { Application, ApplicationEvent } from "@/lib/types";
import { cn } from "@/lib/utils";

const statusOptions = ["saved", "reviewed", "applied", "interview", "offer", "rejected"];

async function fetchApplicationEvents(token: string, applicationId: string) {
  return api.listApplicationEvents(token, applicationId);
}

function toLocalInputValue(value: string | null) {
  if (!value) return "";
  const date = new Date(value);
  const offset = date.getTimezoneOffset();
  const local = new Date(date.getTime() - offset * 60_000);
  return local.toISOString().slice(0, 16);
}

export function ApplicationsWorkspace() {
  const { ready, token } = useAuth();
  const [applications, setApplications] = useState<Application[]>([]);
  const [selected, setSelected] = useState<Application | null>(null);
  const [events, setEvents] = useState<ApplicationEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [notes, setNotes] = useState("");
  const [reminderAt, setReminderAt] = useState("");

  const stats = useMemo(
    () => [
      { label: "Tracked", value: String(applications.length) },
      { label: "Interviewing", value: String(applications.filter((item) => item.status === "interview").length) },
      { label: "Needs follow-up", value: String(applications.filter((item) => item.reminder_at).length) },
    ],
    [applications],
  );

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;

    async function loadApplications() {
      if (!token) {
        if (!cancelled) setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const nextApplications = await api.listApplications(token);
        if (cancelled) return;
        setApplications(nextApplications);
        const initial = nextApplications[0] ?? null;
        setSelected((current) => current ?? initial);
        if (initial) {
          setNotes(initial.notes ?? "");
          setReminderAt(toLocalInputValue(initial.reminder_at));
        }
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load applications.";
        toast.error(message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void loadApplications();
    return () => {
      cancelled = true;
    };
  }, [ready, token]);

  useEffect(() => {
    if (!selected) return;
    setNotes(selected.notes ?? "");
    setReminderAt(toLocalInputValue(selected.reminder_at));
    if (!token) return;
    void fetchApplicationEvents(token, selected.id)
      .then((nextEvents) => {
        setEvents(nextEvents);
      })
      .catch((error: unknown) => {
        const message = error instanceof ApiError ? error.message : "Unable to load activity.";
        toast.error(message);
      });
  }, [selected, token]);

  async function updateSelected(status?: string) {
    if (!token || !selected) return;
    try {
      const updated = await api.updateApplication(token, selected.id, {
        status: status ?? selected.status,
        notes,
        reminder_at: reminderAt ? new Date(reminderAt).toISOString() : undefined,
      });
      setSelected(updated);
      setApplications((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setEvents(await fetchApplicationEvents(token, updated.id));
      toast.success("Application updated.");
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to update application.";
      toast.error(message);
    }
  }

  if (!ready || loading) {
    return (
      <AppShell eyebrow="Applications tracker" title="Keep the state of each role visible after the AI work is done.">
        <div className="app-empty">
          <Loader2 className="size-4 animate-spin" />
          Loading applications...
        </div>
      </AppShell>
    );
  }

  if (!token) {
    return (
      <AppShell eyebrow="Applications tracker" title="Keep the state of each role visible after the AI work is done.">
        <div className="app-panel px-8 py-8">
          <p className="max-w-2xl text-lg leading-8 text-foreground/72">
            Sign in to keep application records, notes, reminders, and version history tied to the jobs you are pursuing.
          </p>
          <Link href="/auth/sign-in" className={`${buttonVariants()} mt-6`}>
            Sign in to continue
          </Link>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell eyebrow="Applications tracker" title="Track every promising role with clean status updates, notes, reminders, and document history.">
      <section className="grid gap-4 md:grid-cols-3">
        {stats.map((stat) => (
          <article key={stat.label} className="app-stat">
            <p className="app-kicker">{stat.label}</p>
            <p className="mt-4 text-3xl font-semibold tracking-tight text-foreground">{stat.value}</p>
          </article>
        ))}
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[340px_minmax(0,1fr)]">
        <aside className="app-panel px-5 py-5 xl:sticky xl:top-28 xl:h-fit">
          <div className="border-b border-border/70 pb-4">
            <p className="app-kicker">Pipeline list</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Tracked applications</h2>
          </div>

          <div className="mt-5 space-y-3">
            {applications.length ? (
              applications.map((application) => (
                <button
                  key={application.id}
                  type="button"
                  onClick={() => setSelected(application)}
                  className={cn(
                    "w-full rounded-3xl border px-4 py-4 text-left transition duration-200",
                    selected?.id === application.id
                      ? "border-primary/40 bg-primary/6 shadow-[0_20px_50px_rgba(69,94,223,0.12)]"
                      : "border-border/70 bg-white/76 hover:-translate-y-0.5 hover:border-primary/25 hover:bg-white",
                  )}
                >
                  <p className="text-base font-semibold text-foreground">{application.job_title ?? application.job_id}</p>
                  <p className="mt-1 text-sm text-foreground/68">{application.company_name ?? "Company pending"}</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Badge variant="secondary">{application.status}</Badge>
                    <Badge variant="outline">{application.source_apply_mode}</Badge>
                  </div>
                  {application.reminder_at ? (
                    <p className="mt-3 text-xs text-foreground/66">Reminder {new Date(application.reminder_at).toLocaleString()}</p>
                  ) : null}
                </button>
              ))
            ) : (
              <div className="app-empty">No applications yet. Create one from a job detail page.</div>
            )}
          </div>
        </aside>

        <section className="app-panel-dark px-5 py-5">
          {selected ? (
            <div className="space-y-6">
              <div className="flex flex-col gap-3 border-b border-white/10 pb-5 lg:flex-row lg:items-end lg:justify-between">
                <div>
                  <p className="app-kicker text-slate-300">Selected application</p>
                  <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white">{selected.job_title ?? selected.job_id}</h2>
                  <p className="mt-2 text-sm text-slate-300">{selected.company_name ?? "Company pending"}</p>
                </div>
                <div className="app-chip border-white/10 bg-white/10 text-white">{selected.status}</div>
              </div>

              <div className="flex flex-wrap gap-2">
                {statusOptions.map((status) => (
                  <button
                    key={status}
                    type="button"
                    onClick={() => void updateSelected(status)}
                    className={cn(
                      "rounded-full border px-3 py-2 text-sm transition",
                      selected.status === status
                        ? "border-white bg-white text-slate-950"
                        : "border-white/15 bg-white/6 text-white hover:bg-white/10",
                    )}
                  >
                    {status}
                  </button>
                ))}
              </div>

              <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
                <div className="space-y-4">
                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <div className="flex items-center gap-2 text-sm text-slate-200">
                      <CalendarClock className="size-4" />
                      Reminder
                    </div>
                    <input
                      className="mt-3 w-full rounded-2xl border border-white/10 bg-white/6 px-3 py-3 text-sm text-white"
                      type="datetime-local"
                      value={reminderAt}
                      onChange={(event) => setReminderAt(event.target.value)}
                    />
                    <p className="mt-3 text-sm leading-7 text-slate-300">
                      Keep follow-up nudges, recruiter replies, and interview prep deadlines visible.
                    </p>
                  </div>

                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <p className="app-kicker text-slate-300">Notes</p>
                    <Textarea
                      className="mt-3 min-h-40 border-white/10 bg-white/6 text-white"
                      value={notes}
                      onChange={(event) => setNotes(event.target.value)}
                      placeholder="Keep interview prep, outreach notes, or next actions here."
                    />
                    <Button className="mt-4 rounded-2xl" onClick={() => void updateSelected()}>
                      Save tracker updates
                    </Button>
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <p className="app-kicker text-slate-300">Document versions</p>
                    <div className="mt-3 space-y-3">
                      {selected.documents.length ? (
                        selected.documents.map((document) => (
                          <div key={document.id} className="rounded-2xl border border-white/10 bg-black/10 px-4 py-4">
                            <div className="flex items-center justify-between gap-3">
                              <div className="flex items-center gap-2">
                                <FileText className="size-4 text-white" />
                                <p className="text-sm font-medium text-white">{document.doc_type.replaceAll("_", " ")}</p>
                              </div>
                              <Badge className="border-0 bg-white/12 text-white">v{document.version_no}</Badge>
                            </div>
                            <p className="mt-2 text-xs uppercase tracking-[0.18em] text-slate-400">{document.format}</p>
                            <p className="mt-2 text-xs text-slate-400">{new Date(document.created_at).toLocaleString()}</p>
                          </div>
                        ))
                      ) : (
                        <p className="text-sm leading-7 text-slate-300">
                          Create the tracker entry before generating resume or cover-letter drafts to store version history here.
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              </div>

              <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                <p className="app-kicker text-slate-300">Timeline</p>
                <div className="mt-4 space-y-3">
                  {events.length ? (
                    events.map((event) => (
                      <div key={event.id} className="rounded-2xl border border-white/10 bg-black/10 px-4 py-4">
                        <p className="text-sm font-medium text-white">{event.event_type}</p>
                        {Object.keys(event.payload).length ? (
                          <p className="mt-2 text-sm leading-7 text-slate-300">{JSON.stringify(event.payload)}</p>
                        ) : null}
                        <p className="mt-2 text-xs text-slate-400">{new Date(event.created_at).toLocaleString()}</p>
                      </div>
                    ))
                  ) : (
                    <div className="app-empty border-white/10 bg-black/10 text-slate-300">No events recorded yet.</div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="app-empty border-white/10 bg-white/6 text-slate-300">Select an application to manage notes and status.</div>
          )}
        </section>
      </section>
    </AppShell>
  );
}
