"use client";

import Link from "next/link";
import { ArrowRight, FileSearch, ShieldCheck, Sparkles, WandSparkles } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const featureCards = [
  {
    title: "Unified role search",
    body: "Search partner feeds or switch into Tavily and Apify discovery without losing the rest of your workflow.",
    icon: FileSearch,
  },
  {
    title: "Grounded AI drafting",
    body: "Tailor resumes and cover letters from verified profile facts, resume uploads, and structured role context.",
    icon: WandSparkles,
  },
  {
    title: "Application control",
    body: "Track statuses, notes, reminders, and generated document versions in one place after the AI work is done.",
    icon: ShieldCheck,
  },
];

const workspaceSteps = [
  "Build a verified profile and keep multiple resumes ready for different lanes.",
  "Search jobs with a cleaner review flow across partner feeds and discovery providers.",
  "Match, tailor, download, and push every promising role into a single tracker.",
];

export default function HomePage() {
  return (
    <main className="app-shell min-h-screen">
      <header className="border-b border-white/70 bg-white/76 backdrop-blur-xl">
        <div className="app-container flex flex-col gap-5 py-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-[0_20px_40px_rgba(69,94,223,0.22)]">
              <Sparkles className="size-4" />
            </div>
            <div>
              <p className="app-kicker">JobFusion</p>
              <p className="text-lg font-semibold text-foreground">Career operating system</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link href="/auth/sign-in" className={cn(buttonVariants({ variant: "ghost" }), "rounded-full px-5")}>
              Sign in
            </Link>
            <Link href="/auth/register" className={cn(buttonVariants(), "rounded-full px-5")}>
              Open workspace
            </Link>
          </div>
        </div>
      </header>

      <section className="app-container py-10 sm:py-14 lg:py-16">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_420px]">
          <section className="app-panel-strong px-6 py-8 sm:px-8 sm:py-10 lg:px-10 lg:py-12">
            <p className="app-kicker">Unified search, grounded drafting, cleaner tracking</p>
            <h1 className="mt-5 max-w-4xl text-4xl font-semibold tracking-tight text-foreground sm:text-5xl lg:text-6xl">
              A modern workspace for job search, resume tailoring, and application follow-through.
            </h1>
            <p className="mt-6 max-w-2xl text-base leading-8 text-foreground/72 sm:text-lg">
              Keep approved-source roles, discovery workflows, AI drafting, and application tracking inside one calm,
              responsive interface instead of bouncing between job boards, docs, and notes.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/auth/register" className={cn(buttonVariants({ size: "lg" }), "rounded-full px-6")}>
                Start with your profile
                <ArrowRight className="ml-2 size-4" />
              </Link>
              <Link href="/jobs" className={cn(buttonVariants({ variant: "outline", size: "lg" }), "rounded-full px-6")}>
                Preview jobs workspace
              </Link>
            </div>
          </section>

          <aside className="app-panel-dark flex flex-col justify-between gap-8 px-6 py-8 sm:px-8 sm:py-10">
            <div>
              <p className="app-kicker text-slate-300">What makes it different</p>
              <h2 className="mt-4 text-2xl font-semibold text-white">Built for the whole job-hunt loop, not one isolated step.</h2>
            </div>
            <div className="space-y-4">
              {workspaceSteps.map((step, index) => (
                <div key={step} className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="text-sm font-medium text-white/92">{`0${index + 1}`}</p>
                  <p className="mt-2 text-sm leading-7 text-slate-300">{step}</p>
                </div>
              ))}
            </div>
          </aside>
        </div>

        <section className="mt-8 grid gap-4 md:grid-cols-3">
          {featureCards.map((card) => {
            const Icon = card.icon;
            return (
              <article key={card.title} className="app-panel px-6 py-6">
                <div className="flex size-11 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <Icon className="size-5" />
                </div>
                <h3 className="mt-5 text-xl font-semibold text-foreground">{card.title}</h3>
                <p className="mt-3 text-sm leading-7 text-foreground/70">{card.body}</p>
              </article>
            );
          })}
        </section>

        <section className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="app-panel px-6 py-6 sm:px-8 sm:py-8">
            <p className="app-kicker">Inside the product</p>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              {[
                ["Jobs workspace", "Filter, review, inspect, and save roles without losing context."],
                ["Profile + resume library", "Keep multiple resumes active, switch providers, and ground every draft."],
                ["Applications tracker", "Turn promising roles into a visible pipeline with notes and reminders."],
                ["Admin control", "Manage partner feeds, discovery connectors, and ingestion visibility."],
              ].map(([title, body]) => (
                <div key={title} className="rounded-3xl border border-border/70 bg-white/76 px-4 py-4">
                  <h3 className="text-base font-semibold text-foreground">{title}</h3>
                  <p className="mt-2 text-sm leading-7 text-foreground/68">{body}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="app-panel px-6 py-6 sm:px-8 sm:py-8">
            <p className="app-kicker">Launch sequence</p>
            <div className="mt-5 space-y-4">
              {[
                "Create your account and save your preferred AI provider.",
                "Upload one or more resumes and keep the best-fit one active.",
                "Search partner feeds or run a discovery prompt across web sources.",
                "Open a role, score the match, tailor documents, and push it into the tracker.",
              ].map((item) => (
                <div key={item} className="flex gap-4 rounded-3xl border border-border/70 bg-white/76 px-4 py-4">
                  <div className="mt-1 size-2 rounded-full bg-primary" />
                  <p className="text-sm leading-7 text-foreground/72">{item}</p>
                </div>
              ))}
            </div>
            <div className="mt-6">
              <Link href="/auth/register" className={cn(buttonVariants({ size: "lg" }), "rounded-full px-6")}>
                Create your workspace
              </Link>
            </div>
          </div>
        </section>
      </section>
    </main>
  );
}
