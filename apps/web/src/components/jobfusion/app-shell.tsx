"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BriefcaseBusiness, Cable, FileText, Layers3, Search, Sparkles } from "lucide-react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { buttonVariants, Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";

const links = [
  { href: "/jobs", label: "Jobs", icon: Search },
  { href: "/profile", label: "Profile", icon: FileText },
  { href: "/applications", label: "Applications", icon: Layers3 },
  { href: "/admin", label: "Admin", icon: Cable },
];

export function AppShell({
  title,
  eyebrow,
  hideHero = false,
  children,
}: {
  title: string;
  eyebrow: string;
  hideHero?: boolean;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { user, ready, signOut } = useAuth();

  return (
    <div className="app-shell">
      <header className="sticky top-0 z-30 border-b border-white/70 bg-white/72 backdrop-blur-xl">
        <div className="app-container flex flex-col gap-4 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:gap-8">
            <Link href="/" className="flex items-center gap-3">
              <div className="flex size-11 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-[0_12px_32px_rgba(69,94,223,0.25)]">
                <Sparkles className="size-4" />
              </div>
              <div>
                <p className="app-kicker">JobFusion</p>
                <p className="text-lg font-semibold text-foreground">Career workspace</p>
              </div>
            </Link>
            <nav className="app-nav w-full max-w-max overflow-x-auto">
              {links.map((link) => {
                const Icon = link.icon;
                const active = pathname.startsWith(link.href);
                return (
                  <Link
                    key={link.href}
                    href={link.href}
                    className={cn("app-nav-link shrink-0", active && "app-nav-link-active")}
                  >
                    <Icon className="size-4" />
                    {link.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center justify-between gap-3 lg:justify-end">
            {ready && user ? (
              <>
                <div className="hidden text-right sm:block">
                  <p className="text-sm font-medium text-foreground">{user.full_name ?? user.email}</p>
                  <p className="app-kicker mt-1">Signed in</p>
                </div>
                <Avatar className="size-10 border border-white/80 bg-white">
                  <AvatarFallback>{(user.full_name ?? user.email).slice(0, 2).toUpperCase()}</AvatarFallback>
                </Avatar>
                <Button variant="outline" size="sm" onClick={() => void signOut()}>
                  Sign out
                </Button>
              </>
            ) : (
              <div className="flex items-center gap-2">
                <Link href="/auth/sign-in" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                  Sign in
                </Link>
                <Link href="/auth/register" className={buttonVariants({ size: "sm" })}>
                  <BriefcaseBusiness data-icon="inline-start" />
                  Create account
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="app-container py-8 sm:py-10">
        {hideHero ? null : (
          <section className="app-panel-strong px-6 py-8 sm:px-8 sm:py-10">
            <p className="app-kicker">{eyebrow}</p>
            <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <h1 className="app-section-title max-w-4xl">{title}</h1>
              <div className="app-chip self-start lg:self-auto">
                <span className="size-2 rounded-full bg-primary" />
                Responsive workspace
              </div>
            </div>
          </section>
        )}

        <div className={hideHero ? "" : "mt-8"}>{children}</div>
      </main>
    </div>
  );
}
