"use client";

import Link from "next/link";
import { startTransition, useDeferredValue, useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  Bookmark,
  BriefcaseBusiness,
  ChevronDown,
  Loader2,
  MapPin,
  RefreshCcw,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";

import { AppShell } from "@/components/jobfusion/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api";
import type { JobDetail, JobSearchResponse, JobSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

const STORAGE_KEY = "jobfusion.jobs.workspace.v1";

const remoteOptions = ["all", "remote", "hybrid", "onsite"];
const employmentOptions = ["all", "full_time", "contract", "part_time", "internship"];
const experienceOptions = ["all", "entry", "mid", "senior", "lead"];
const recencyOptions = [
  { value: "all", label: "Any time" },
  { value: "1", label: "Last 24 hours" },
  { value: "3", label: "Last 3 days" },
  { value: "7", label: "Last 7 days" },
  { value: "14", label: "Last 2 weeks" },
  { value: "30", label: "Last 30 days" },
];
const modeOptions = [
  { value: "partner", label: "Partner feeds" },
  { value: "tavily", label: "Tavily discovery" },
  { value: "apify", label: "Apify discovery" },
  { value: "linkedin_public_experimental", label: "LinkedIn experimental" },
];
const discoveryPromptPresets = [
  'Use Apify to search "data engineer" roles in the last 24 hours in the United States with visa sponsorship.',
  'Use Tavily to search for remote data analyst roles posted this week with salary information.',
  'Use Apify to find junior machine learning and data science roles under 25 applicants.',
];

type PersistedState = {
  query: string;
  mode: string;
  location: string;
  remoteType: string;
  employmentType: string;
  experienceLevel: string;
  source: string;
  salaryMin: string;
  salaryMax: string;
  postedWithinDays: string;
  sort: string;
  selectedJobId: string | null;
  showAdvanced: boolean;
};

function formatSalary(job: JobDetail | JobSummary) {
  if (job.salary_min == null && job.salary_max == null) return "Compensation not listed";
  const currency = job.salary_currency ?? "USD";
  const formatter = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  });
  if (job.salary_min != null && job.salary_max != null) {
    return `${formatter.format(job.salary_min)} - ${formatter.format(job.salary_max)}`;
  }
  return formatter.format(job.salary_max ?? job.salary_min ?? 0);
}

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : "Recent";
}

function metadataString(value: unknown, fallback: string) {
  return typeof value === "string" && value.trim() ? value.trim() : fallback;
}

export function JobsWorkspace() {
  const { token } = useAuth();
  const [hydrated, setHydrated] = useState(false);
  const [usedStoredState, setUsedStoredState] = useState(false);
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("partner");
  const [location, setLocation] = useState("");
  const [remoteType, setRemoteType] = useState("all");
  const [employmentType, setEmploymentType] = useState("all");
  const [experienceLevel, setExperienceLevel] = useState("all");
  const [source, setSource] = useState("all");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [postedWithinDays, setPostedWithinDays] = useState("all");
  const [sort, setSort] = useState("relevance");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [data, setData] = useState<JobSearchResponse | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<JobDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [refreshRequested, setRefreshRequested] = useState(false);
  const deferredQuery = useDeferredValue(query);
  const deferredLocation = useDeferredValue(location);
  const isDiscoveryMode = mode === "tavily" || mode === "apify";

  const workspaceStats = useMemo(
    () => [
      { label: "Open roles", value: loading ? "..." : String(data?.total ?? 0) },
      { label: "Visible sources", value: String(Object.keys(data?.facets.source_primary ?? {}).length) },
      { label: "Active lane", value: modeOptions.find((option) => option.value === mode)?.label ?? "Partner feeds" },
    ],
    [data, loading, mode],
  );

  const sourceOptions = useMemo(() => ["all", ...Object.keys(data?.facets.source_primary ?? {})], [data]);

  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as PersistedState;
        setQuery(parsed.query ?? "");
        setMode(parsed.mode ?? "partner");
        setLocation(parsed.location ?? "");
        setRemoteType(parsed.remoteType ?? "all");
        setEmploymentType(parsed.employmentType ?? "all");
        setExperienceLevel(parsed.experienceLevel ?? "all");
        setSource(parsed.source ?? "all");
        setSalaryMin(parsed.salaryMin ?? "");
        setSalaryMax(parsed.salaryMax ?? "");
        setPostedWithinDays(parsed.postedWithinDays ?? "all");
        setSort(parsed.sort ?? "relevance");
        setSelectedJobId(parsed.selectedJobId ?? null);
        setShowAdvanced(Boolean(parsed.showAdvanced));
        setUsedStoredState(true);
      }
    } catch {
      // Ignore invalid persisted state and fall back to defaults.
    } finally {
      setHydrated(true);
    }
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    const payload: PersistedState = {
      query,
      mode,
      location,
      remoteType,
      employmentType,
      experienceLevel,
      source,
      salaryMin,
      salaryMax,
      postedWithinDays,
      sort,
      selectedJobId,
      showAdvanced,
    };
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  }, [
    employmentType,
    experienceLevel,
    hydrated,
    location,
    mode,
    postedWithinDays,
    query,
    remoteType,
    salaryMax,
    salaryMin,
    selectedJobId,
    showAdvanced,
    sort,
    source,
  ]);

  useEffect(() => {
    let cancelled = false;
    void api
      .listConnectors()
      .then((connectors) => {
        if (cancelled || usedStoredState) return;
        const control = connectors.find((connector) => connector.slug === "discovery_control");
        const configuredMode = String(control?.config_json?.mode ?? "partner");
        setMode((current) => (current === "partner" ? configuredMode : current));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [usedStoredState]);

  const jobParams = useMemo(() => {
    const params = new URLSearchParams();
    if (deferredQuery.trim()) params.set("q", deferredQuery.trim());
    params.set("mode", mode);
    if (deferredLocation.trim()) params.set("location", deferredLocation.trim());
    if (remoteType !== "all") params.set("remote_type", remoteType);
    if (employmentType !== "all") params.set("employment_type", employmentType);
    if (experienceLevel !== "all") params.set("experience_level", experienceLevel);
    if (source !== "all") params.set("source", source);
    if (salaryMin) params.set("salary_min", salaryMin);
    if (salaryMax) params.set("salary_max", salaryMax);
    if (postedWithinDays !== "all") params.set("posted_within_days", postedWithinDays);
    params.set("sort", sort);
    params.set("page_size", "18");
    return params;
  }, [
    deferredLocation,
    deferredQuery,
    employmentType,
    experienceLevel,
    mode,
    postedWithinDays,
    remoteType,
    salaryMax,
    salaryMin,
    sort,
    source,
  ]);

  useEffect(() => {
    if (!hydrated) return;
    let cancelled = false;

    async function loadJobs() {
      setLoading(true);
      try {
        const next = await api.searchJobs(jobParams, { refresh: refreshRequested });
        if (cancelled) return;
        setData(next);
        if (next.items.length > 0) {
          setSelectedJobId((current) => (current && next.items.some((item) => item.id === current) ? current : next.items[0].id));
        } else {
          setSelectedJobId(null);
          setSelectedJob(null);
        }
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load jobs.";
        toast.error(message);
      } finally {
        if (!cancelled) {
          setLoading(false);
          setRefreshRequested(false);
        }
      }
    }

    void loadJobs();
    return () => {
      cancelled = true;
    };
  }, [hydrated, jobParams, refreshRequested]);

  useEffect(() => {
    if (!selectedJobId) return;
    const currentJobId = selectedJobId;
    let cancelled = false;

    async function loadDetail() {
      setDetailLoading(true);
      try {
        const detail = await api.getJob(currentJobId);
        if (!cancelled) setSelectedJob(detail);
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load job detail.";
        toast.error(message);
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    }

    void loadDetail();
    return () => {
      cancelled = true;
    };
  }, [selectedJobId]);

  async function toggleSave(jobId: string, saved: boolean) {
    if (!token) {
      toast.error("Sign in to save jobs.");
      return;
    }

    try {
      if (saved) {
        await api.unsaveJob(jobId, token);
      } else {
        await api.saveJob(jobId, token);
      }
      toast.success(saved ? "Removed from saved jobs." : "Saved for later.");
      setData((current) =>
        current
          ? {
              ...current,
              items: current.items.map((item) => (item.id === jobId ? { ...item, saved: !saved } : item)),
            }
          : current,
      );
      setSelectedJob((current) => (current && current.id === jobId ? { ...current, saved: !saved } : current));
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to update saved jobs.";
      toast.error(message);
    }
  }

  const structuredDetails = (selectedJob?.metadata_json?.structured_details as Record<string, unknown> | undefined) ?? {};
  const roleSummary = metadataString(
    structuredDetails.role_summary,
    (selectedJob?.description_clean ?? selectedJob?.description_raw ?? "Description unavailable.").slice(0, 420),
  );
  const responsibilities = Array.isArray(structuredDetails.responsibilities)
    ? (structuredDetails.responsibilities as string[])
    : [];
  const qualifications = Array.isArray(structuredDetails.qualifications)
    ? (structuredDetails.qualifications as string[])
    : [];
  const benefits = Array.isArray(structuredDetails.benefits) ? (structuredDetails.benefits as string[]) : [];
  const whyItStandsOut = metadataString(structuredDetails.why_it_stands_out, "");
  const applicantValue = selectedJob
    ? (() => {
        const raw = selectedJob.metadata_json?.["applicant_count"];
        if (typeof raw === "number" || typeof raw === "string") {
          return String(raw);
        }
        if (selectedJob.applicant_count != null) {
          return String(selectedJob.applicant_count);
        }
        return "Unknown";
      })()
    : "Unknown";

  return (
    <AppShell
      eyebrow="Unified search"
      title="Search, refine, and review job opportunities in a cleaner workspace that keeps context visible."
      hideHero
    >
      <section className="grid gap-4 md:grid-cols-3">
        {workspaceStats.map((stat) => (
          <article key={stat.label} className="app-stat">
            <p className="app-kicker">{stat.label}</p>
            <p className="mt-4 text-3xl font-semibold tracking-tight text-foreground">{stat.value}</p>
          </article>
        ))}
      </section>

      <section className="app-panel mt-6 px-5 py-5 sm:px-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="app-kicker">Search pane</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">Build the search first, then inspect the list.</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="app-chip">{modeOptions.find((option) => option.value === mode)?.label}</span>
              <span className="app-chip">{employmentType === "all" ? "All employment types" : employmentType.replaceAll("_", " ")}</span>
              <span className="app-chip">{experienceLevel === "all" ? "All levels" : `${experienceLevel} level`}</span>
              <span className="app-chip">{postedWithinDays === "all" ? "Any recency" : `${postedWithinDays} day window`}</span>
              <span className="app-chip">{sort}</span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" className="rounded-2xl" onClick={() => setRefreshRequested(true)} disabled={loading}>
              <RefreshCcw className={cn("mr-2 size-4", loading && refreshRequested ? "animate-spin" : "")} />
              Fetch new jobs
            </Button>
            <Button variant="outline" className="rounded-2xl" onClick={() => setShowAdvanced((current) => !current)}>
              <ChevronDown className={cn("mr-2 size-4", showAdvanced && "rotate-180")} />
              {showAdvanced ? "Hide advanced filters" : "Show advanced filters"}
            </Button>
          </div>
        </div>

        <div className="mt-5 grid gap-4 lg:grid-cols-[1.2fr_repeat(4,minmax(0,0.7fr))]">
          <label className="block space-y-2 text-sm font-medium text-foreground">
            {isDiscoveryMode ? "Discovery prompt" : "Title or keywords"}
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={
                isDiscoveryMode
                  ? 'Use Tavily or Apify to search for data engineer roles with sponsorship in the last 24 hours...'
                  : "Data engineer, analytics engineer, junior data scientist..."
              }
            />
          </label>

          <label className="block space-y-2 text-sm font-medium text-foreground">
            Search mode
            <select className="app-field" value={mode} onChange={(event) => startTransition(() => setMode(event.target.value))}>
              {modeOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label className="block space-y-2 text-sm font-medium text-foreground">
            Employment type
            <select className="app-field" value={employmentType} onChange={(event) => startTransition(() => setEmploymentType(event.target.value))}>
              {employmentOptions.map((option) => (
                <option key={option} value={option}>
                  {option === "all" ? "All types" : option.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>

          <label className="block space-y-2 text-sm font-medium text-foreground">
            Experience level
            <select className="app-field" value={experienceLevel} onChange={(event) => startTransition(() => setExperienceLevel(event.target.value))}>
              {experienceOptions.map((option) => (
                <option key={option} value={option}>
                  {option === "all" ? "All levels" : option}
                </option>
              ))}
            </select>
          </label>

          <label className="block space-y-2 text-sm font-medium text-foreground">
            Sort
            <select className="app-field" value={sort} onChange={(event) => startTransition(() => setSort(event.target.value))}>
              <option value="relevance">Relevance</option>
              <option value="recency">Recency</option>
              <option value="salary">Salary</option>
            </select>
          </label>
        </div>

        {showAdvanced ? (
          <div className="mt-5 grid gap-4 rounded-[1.5rem] border border-border/70 bg-background/72 px-4 py-4 lg:grid-cols-4">
            <label className="block space-y-2 text-sm font-medium text-foreground">
              Location
              <Input value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Remote, Chicago, Austin..." />
            </label>

            <label className="block space-y-2 text-sm font-medium text-foreground">
              Source
              <select className="app-field" value={source} onChange={(event) => startTransition(() => setSource(event.target.value))}>
                {sourceOptions.map((option) => (
                  <option key={option} value={option}>
                    {option === "all" ? "All sources" : option}
                  </option>
                ))}
              </select>
            </label>

            <label className="block space-y-2 text-sm font-medium text-foreground">
              Posting recency
              <select className="app-field" value={postedWithinDays} onChange={(event) => startTransition(() => setPostedWithinDays(event.target.value))}>
                {recencyOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>

            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Remote type</p>
              <div className="flex flex-wrap gap-2">
                {remoteOptions.map((option) => (
                  <button
                    key={option}
                    type="button"
                    onClick={() => startTransition(() => setRemoteType(option))}
                    className={cn(
                      "rounded-full border px-3 py-2 text-sm transition",
                      remoteType === option
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border/70 bg-white text-foreground/72 hover:border-primary/30 hover:text-foreground",
                    )}
                  >
                    {option}
                  </button>
                ))}
              </div>
            </div>

            <label className="block space-y-2 text-sm font-medium text-foreground">
              Salary min
              <Input type="number" inputMode="numeric" value={salaryMin} onChange={(event) => setSalaryMin(event.target.value)} placeholder="120000" />
            </label>

            <label className="block space-y-2 text-sm font-medium text-foreground">
              Salary max
              <Input type="number" inputMode="numeric" value={salaryMax} onChange={(event) => setSalaryMax(event.target.value)} placeholder="220000" />
            </label>

            {isDiscoveryMode ? (
              <div className="lg:col-span-2">
                <p className="app-kicker">Prompt starters</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {discoveryPromptPresets.map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => startTransition(() => setQuery(preset))}
                      className="rounded-full border border-border/70 bg-white px-3 py-2 text-left text-xs leading-5 text-foreground/72 transition hover:border-primary/30 hover:bg-primary/5 hover:text-foreground"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_390px]">
        <section className="app-panel px-5 py-5">
          <div className="flex flex-col gap-3 border-b border-border/70 pb-5 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="app-kicker">Result set</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
                {loading ? "Searching roles..." : `${data?.total ?? 0} roles ready to review`}
              </h2>
              <p className="mt-3 max-w-2xl text-sm leading-7 text-foreground/68">
                Discovery queries are cached briefly so you can leave the page and come back without immediately re-running the provider.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <span className="app-chip">
                <Sparkles className="size-3.5" />
                {modeOptions.find((option) => option.value === mode)?.label}
              </span>
              <span className="app-chip">{sourceOptions.length - 1} sources</span>
            </div>
          </div>

          <div className="mt-5">
            {loading ? (
              <div className="app-empty">
                <Loader2 className="size-4 animate-spin" />
                Loading roles...
              </div>
            ) : data?.items.length ? (
              <div className="space-y-3">
                {data.items.map((job) => (
                  <article
                    key={job.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => startTransition(() => setSelectedJobId(job.id))}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        startTransition(() => setSelectedJobId(job.id));
                      }
                    }}
                    className={cn(
                      "rounded-3xl border px-5 py-5 text-left transition duration-200",
                      selectedJobId === job.id
                        ? "border-primary/40 bg-primary/6 shadow-[0_28px_60px_rgba(69,94,223,0.12)]"
                        : "border-border/70 bg-white/72 hover:-translate-y-0.5 hover:border-primary/25 hover:bg-white",
                    )}
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div className="min-w-0">
                        <h3 className="text-xl font-semibold text-foreground">{job.title}</h3>
                        <p className="mt-1 text-sm text-foreground/70">{job.company_name}</p>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        onClick={(event) => {
                          event.stopPropagation();
                          void toggleSave(job.id, job.saved);
                        }}
                        className="rounded-full"
                      >
                        <Bookmark className={cn(job.saved ? "fill-current" : "")} />
                      </Button>
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2">
                      {job.remote_type ? <Badge variant="secondary">{job.remote_type}</Badge> : null}
                      {job.employment_type ? <Badge variant="secondary">{job.employment_type}</Badge> : null}
                      <Badge variant="outline">{job.source_primary}</Badge>
                      {job.confidence_label ? <Badge variant="outline">{job.confidence_label}</Badge> : null}
                      {job.experience_level ? <Badge variant="outline">{job.experience_level}</Badge> : null}
                    </div>

                    <div className="mt-4 grid gap-3 text-sm text-foreground/70 sm:grid-cols-2 xl:grid-cols-4">
                      <div className="flex items-center gap-2">
                        <MapPin className="size-4 text-primary" />
                        <span>{job.location_text ?? "Location flexible"}</span>
                      </div>
                      <div>{formatDate(job.posted_at)}</div>
                      <div>{formatSalary(job)}</div>
                      <div>{job.applicant_count != null ? `<${job.applicant_count} applicants` : "Applicant count unavailable"}</div>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <div className="app-empty">
                {isDiscoveryMode
                  ? "No normalized job postings matched that prompt yet. Try broadening the prompt or click Fetch new jobs after refining it."
                  : "No roles matched that query. Try broadening the title, location, or source filters."}
              </div>
            )}
          </div>
        </section>

        <aside className="app-panel-dark px-5 py-5 xl:sticky xl:top-28 xl:h-fit">
          {detailLoading ? (
            <div className="app-empty border-white/10 bg-white/6 text-slate-300">
              <Loader2 className="size-4 animate-spin" />
              Loading selected role...
            </div>
          ) : selectedJob ? (
            <div className="space-y-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="app-kicker text-slate-300">Selected role</p>
                  <h2 className="mt-3 text-2xl font-semibold text-white">{selectedJob.title}</h2>
                  <p className="mt-2 text-sm text-slate-300">{selectedJob.company_name}</p>
                </div>
                {selectedJob.remote_type ? (
                  <span className="app-chip border-white/10 bg-white/10 text-white">{selectedJob.remote_type}</span>
                ) : null}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Location</p>
                  <p className="mt-2 text-sm font-medium text-white">{selectedJob.location_text ?? "Location flexible"}</p>
                </div>
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Compensation</p>
                  <p className="mt-2 text-sm font-medium text-white">{formatSalary(selectedJob)}</p>
                </div>
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Employment</p>
                  <p className="mt-2 text-sm font-medium text-white">{selectedJob.employment_type ?? "Not specified"}</p>
                </div>
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Applicants</p>
                  <p className="mt-2 text-sm font-medium text-white">{applicantValue}</p>
                </div>
              </div>

              <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                <p className="app-kicker text-slate-400">Role summary</p>
                <p className="mt-3 text-sm leading-7 text-slate-200">{roleSummary}</p>
              </div>

              {responsibilities.length ? (
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Responsibilities</p>
                  <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-7 text-slate-200">
                    {responsibilities.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {qualifications.length ? (
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Qualifications</p>
                  <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-7 text-slate-200">
                    {qualifications.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {benefits.length ? (
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Benefits</p>
                  <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-7 text-slate-200">
                    {benefits.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {whyItStandsOut ? (
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-400">Why it stands out</p>
                  <p className="mt-3 text-sm leading-7 text-slate-200">{whyItStandsOut}</p>
                </div>
              ) : null}

              {selectedJob.skills.length ? (
                <div className="flex flex-wrap gap-2">
                  {selectedJob.skills.map((skill) => (
                    <span key={skill} className="app-chip border-white/10 bg-white/10 text-white">
                      {skill}
                    </span>
                  ))}
                </div>
              ) : null}

              <div className="grid gap-3">
                <Link href={`/jobs/${selectedJob.id}`} className={cn(buttonVariants({ size: "lg" }), "rounded-2xl")}>
                  <BriefcaseBusiness className="mr-2 size-4" />
                  Open full job detail
                </Link>
                <a
                  href={selectedJob.apply_url ?? selectedJob.canonical_url ?? "#"}
                  target="_blank"
                  rel="noreferrer"
                  className={cn(buttonVariants({ variant: "outline", size: "lg" }), "rounded-2xl border-white/15 bg-white/6 text-white hover:bg-white/10")}
                >
                  <ArrowUpRight className="mr-2 size-4" />
                  Open application link
                </a>
              </div>
            </div>
          ) : (
            <div className="app-empty border-white/10 bg-white/6 text-slate-300">Select a role to inspect it here.</div>
          )}
        </aside>
      </section>
    </AppShell>
  );
}
