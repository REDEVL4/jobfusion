"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ArrowRight, BriefcaseBusiness, ShieldCheck, Sparkles, WandSparkles } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/use-auth";
import { ApiError } from "@/lib/api";

export function AuthForm({ mode }: { mode: "sign-in" | "register" }) {
  const router = useRouter();
  const { signIn, register } = useAuth();
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "");
    const password = String(form.get("password") ?? "");
    const fullName = String(form.get("full_name") ?? "");

    try {
      if (mode === "register") {
        await register({ email, password, full_name: fullName });
      } else {
        await signIn({ email, password });
      }
      toast.success(mode === "register" ? "Workspace ready." : "Welcome back.");
      router.push("/jobs");
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Something went wrong.";
      toast.error(message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="app-shell min-h-screen px-5 py-6 sm:px-6 sm:py-8">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
        <div className="flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex size-11 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-[0_20px_40px_rgba(69,94,223,0.22)]">
              <Sparkles className="size-4" />
            </div>
            <div>
              <p className="app-kicker">JobFusion</p>
              <p className="text-lg font-semibold text-foreground">Career workspace</p>
            </div>
          </Link>
          <Link href="/" className="text-sm font-medium text-foreground/72 transition-colors hover:text-foreground">
            Back to overview
          </Link>
        </div>

        <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
          <section className="app-panel-dark flex flex-col justify-between gap-8 px-6 py-8 sm:px-8 sm:py-10">
            <div>
              <p className="app-kicker text-slate-300">{mode === "register" ? "Create account" : "Sign in"}</p>
              <h1 className="mt-5 max-w-xl text-4xl font-semibold tracking-tight text-white sm:text-5xl">
                {mode === "register" ? "Build a calmer system for the whole job hunt." : "Pick the search back up without losing context."}
              </h1>
              <p className="mt-5 max-w-xl text-base leading-8 text-slate-300">
                Search roles, tailor grounded documents, and keep applications organized in one responsive product workspace.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              {[
                {
                  icon: BriefcaseBusiness,
                  title: "Search",
                  body: "Review partner and discovery results in one place.",
                },
                {
                  icon: WandSparkles,
                  title: "Tailor",
                  body: "Generate grounded drafts from profile facts and resumes.",
                },
                {
                  icon: ShieldCheck,
                  title: "Track",
                  body: "Keep statuses, reminders, and versions visible.",
                },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.title} className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                    <div className="flex size-10 items-center justify-center rounded-2xl bg-white/10 text-white">
                      <Icon className="size-4" />
                    </div>
                    <h2 className="mt-4 text-base font-semibold text-white">{item.title}</h2>
                    <p className="mt-2 text-sm leading-7 text-slate-300">{item.body}</p>
                  </div>
                );
              })}
            </div>
          </section>

          <form onSubmit={onSubmit} className="app-panel flex flex-col gap-6 px-6 py-8 sm:px-8 sm:py-10">
            <div>
              <p className="app-kicker">{mode === "register" ? "New workspace" : "Existing workspace"}</p>
              <h2 className="mt-4 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                {mode === "register" ? "Start with your profile." : "Welcome back."}
              </h2>
              <p className="mt-3 max-w-lg text-sm leading-7 text-foreground/70">
                {mode === "register"
                  ? "Create your account to set up your profile, resume library, AI provider, and job search lanes."
                  : "Sign in to continue from your search queue, active resume, and application tracker."}
              </p>
            </div>

            {mode === "register" ? (
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-foreground" htmlFor="full_name">
                  Full name
                </label>
                <Input id="full_name" name="full_name" placeholder="Avery Candidate" required />
              </div>
            ) : null}
            <div className="flex flex-col gap-2">
              <label className="text-sm font-medium text-foreground" htmlFor="email">
                Email
              </label>
              <Input id="email" type="email" name="email" placeholder="you@example.com" required />
            </div>
            <div className="flex flex-col gap-2">
              <label className="text-sm font-medium text-foreground" htmlFor="password">
                Password
              </label>
              <Input id="password" type="password" name="password" placeholder="Minimum 8 characters" required />
            </div>

            <Button disabled={pending} size="lg" type="submit" className="rounded-2xl">
              {pending ? "Working..." : mode === "register" ? "Create account" : "Sign in"}
              <ArrowRight className="ml-2 size-4" />
            </Button>

            <p className="text-sm text-muted-foreground">
              {mode === "register" ? "Already have an account?" : "Need an account?"}{" "}
              <Link
                className="font-medium text-foreground underline-offset-4 hover:underline"
                href={mode === "register" ? "/auth/sign-in" : "/auth/register"}
              >
                {mode === "register" ? "Sign in" : "Register"}
              </Link>
            </p>
          </form>
        </div>
      </div>
    </div>
  );
}
