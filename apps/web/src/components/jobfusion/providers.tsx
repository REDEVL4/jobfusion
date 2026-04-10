"use client";

import { ThemeProvider } from "next-themes";

import { AuthProvider } from "@/hooks/use-auth";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="light" forcedTheme="light">
      <AuthProvider>{children}</AuthProvider>
    </ThemeProvider>
  );
}

