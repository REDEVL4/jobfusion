"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Activity, Cable, Loader2, RefreshCcw, Save, ServerCog } from "lucide-react";
import { toast } from "sonner";

import { AppShell } from "@/components/jobfusion/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { api, ApiError } from "@/lib/api";
import type { AdminConnector, IngestionRun } from "@/lib/types";

async function loadAdminBundle() {
  const [connectors, runs] = await Promise.all([api.listConnectors(), api.listIngestionRuns()]);
  return { connectors, runs };
}

export function AdminWorkspace() {
  const [connectors, setConnectors] = useState<AdminConnector[]>([]);
  const [runs, setRuns] = useState<IngestionRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, Record<string, unknown>>>({});
  const discoveryControl = connectors.find((connector) => connector.slug === "discovery_control");

  const adminStats = useMemo(
    () => [
      { label: "Connectors", value: String(connectors.filter((connector) => connector.slug !== "discovery_control").length) },
      { label: "Enabled", value: String(connectors.filter((connector) => connector.slug !== "discovery_control" && connector.is_enabled).length) },
      { label: "Recent failures", value: String(runs.filter((run) => run.status === "failed").length) },
    ],
    [connectors, runs],
  );

  const connectorMap = useMemo(
    () =>
      Object.fromEntries(
        connectors.map((connector) => [
          connector.slug,
          drafts[connector.slug] ?? {
            display_name: connector.display_name,
            config_json: connector.config_json,
            is_enabled: connector.is_enabled,
          },
        ]),
      ),
    [connectors, drafts],
  );

  async function refresh() {
    setLoading(true);
    try {
      const bundle = await loadAdminBundle();
      setConnectors(bundle.connectors);
      setRuns(bundle.runs);
      setDrafts({});
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to load admin data.";
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    async function initialLoad() {
      setLoading(true);
      try {
        const bundle = await loadAdminBundle();
        if (cancelled) return;
        setConnectors(bundle.connectors);
        setRuns(bundle.runs);
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Unable to load admin data.";
        toast.error(message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void initialLoad();
    return () => {
      cancelled = true;
    };
  }, []);

  function updateDraft(slug: string, nextPartial: Record<string, unknown>) {
    setDrafts((current) => {
      const base = connectorMap[slug] ?? {};
      return {
        ...current,
        [slug]: {
          ...base,
          ...nextPartial,
        },
      };
    });
  }

  async function seedDemoJobs() {
    setBusyKey("seed");
    try {
      await api.seedDemoJobs();
      toast.success("Demo feed ingested.");
      await refresh();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to ingest demo jobs.";
      toast.error(message);
    } finally {
      setBusyKey(null);
    }
  }

  async function saveConnector(connector: AdminConnector) {
    const draft = connectorMap[connector.slug];
    setBusyKey(`save:${connector.slug}`);
    try {
      await api.updateConnector(connector.slug, {
        display_name: String(draft.display_name ?? connector.display_name),
        is_enabled: Boolean(draft.is_enabled ?? connector.is_enabled),
        config_json: (draft.config_json as Record<string, unknown>) ?? connector.config_json,
      });
      toast.success(`${connector.display_name} settings saved.`);
      await refresh();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to save connector.";
      toast.error(message);
    } finally {
      setBusyKey(null);
    }
  }

  async function syncConnector(slug: string) {
    setBusyKey(`sync:${slug}`);
    try {
      await api.syncConnector(slug);
      toast.success(`${slug} sync finished.`);
      await refresh();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to sync connector.";
      toast.error(message);
    } finally {
      setBusyKey(null);
    }
  }

  return (
    <AppShell eyebrow="Admin" title="Run ingestion, manage connector lanes, and keep search infrastructure visible from one control room.">
      {loading ? (
        <div className="app-empty">
          <Loader2 className="size-4 animate-spin" />
          Loading connector visibility...
        </div>
      ) : (
        <>
          <section className="grid gap-4 md:grid-cols-3">
            {adminStats.map((stat) => (
              <article key={stat.label} className="app-stat">
                <p className="app-kicker">{stat.label}</p>
                <p className="mt-4 text-3xl font-semibold tracking-tight text-foreground">{stat.value}</p>
              </article>
            ))}
          </section>

          <section className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
            <section className="app-panel px-6 py-6 sm:px-8 sm:py-8">
              <div className="flex flex-col gap-4 border-b border-border/70 pb-5 lg:flex-row lg:items-end lg:justify-between">
                <div>
                  <p className="app-kicker">Connector control</p>
                  <h2 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">Approved source health</h2>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" className="rounded-2xl" onClick={() => void refresh()}>
                    <RefreshCcw className="mr-2 size-4" />
                    Refresh
                  </Button>
                  <Button className="rounded-2xl" onClick={() => void seedDemoJobs()} disabled={busyKey === "seed"}>
                    <ServerCog className="mr-2 size-4" />
                    Seed demo jobs
                  </Button>
                </div>
              </div>

              <div className="mt-6 space-y-4">
                {connectors.map((connector) => {
                  if (connector.slug === "discovery_control") return null;

                  const draft = connectorMap[connector.slug];
                  const configJson = (draft.config_json as Record<string, unknown>) ?? {};
                  const syncSupportedModes = new Set(["local_seed", "approved_public_feed", "tavily", "apify"]);
                  const syncEnabled = syncSupportedModes.has(connector.mode ?? "");
                  const syncLabel =
                    connector.mode === "partner_scaffold"
                      ? "Credential scaffold only"
                      : connector.mode === "control"
                        ? "Managed via discovery control"
                        : "Run connector sync";

                  return (
                    <article key={connector.id} className="rounded-[2rem] border border-border/70 bg-white/78 px-5 py-5">
                      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                        <div>
                          <h3 className="text-xl font-semibold text-foreground">{connector.display_name}</h3>
                          <p className="mt-1 text-sm text-foreground/66">{connector.slug}</p>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Badge variant={connector.is_enabled ? "default" : "secondary"}>
                            {connector.is_enabled ? "enabled" : "disabled"}
                          </Badge>
                          <Badge variant="outline">{connector.mode ?? connector.connector_type}</Badge>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-3 text-sm text-foreground/70 md:grid-cols-3">
                        <div className="rounded-2xl border border-border/70 bg-background/72 px-4 py-3">
                          <p className="app-kicker">Indexed</p>
                          <p className="mt-2 font-medium text-foreground">{connector.job_count} jobs</p>
                        </div>
                        <div className="rounded-2xl border border-border/70 bg-background/72 px-4 py-3">
                          <p className="app-kicker">Last sync</p>
                          <p className="mt-2 font-medium text-foreground">
                            {connector.last_synced_at ? new Date(connector.last_synced_at).toLocaleString() : "Not run yet"}
                          </p>
                        </div>
                        <div className="rounded-2xl border border-border/70 bg-background/72 px-4 py-3">
                          <p className="app-kicker">Latest run</p>
                          <p className="mt-2 font-medium text-foreground">
                            {connector.last_run ? `${connector.last_run.status} · ${connector.last_run.upserted_count} upserts` : "No history"}
                          </p>
                        </div>
                      </div>

                      <div className="mt-5 grid gap-5 lg:grid-cols-[240px_minmax(0,1fr)]">
                        <div className="space-y-3">
                          <label className="block space-y-2 text-sm font-medium text-foreground">
                            Display name
                            <Input
                              value={String(draft.display_name ?? connector.display_name)}
                              onChange={(event) => updateDraft(connector.slug, { display_name: event.target.value })}
                            />
                          </label>
                          <label className="flex items-center gap-2 text-sm text-foreground">
                            <input
                              type="checkbox"
                              checked={Boolean(draft.is_enabled ?? connector.is_enabled)}
                              onChange={(event) => updateDraft(connector.slug, { is_enabled: event.target.checked })}
                            />
                            Enable connector
                          </label>
                          {connector.docs_url ? (
                            <Link className="text-sm font-medium text-primary underline-offset-4 hover:underline" href={connector.docs_url} target="_blank">
                              Open connector docs
                            </Link>
                          ) : null}
                        </div>

                        <div className="grid gap-4 md:grid-cols-2">
                          {connector.config_fields.length ? (
                            connector.config_fields.map((field) => (
                              <label key={field.key} className="block space-y-2 text-sm font-medium text-foreground">
                                {field.label}
                                <Input
                                  type={field.secret ? "password" : "text"}
                                  value={String(configJson[field.key] ?? "")}
                                  placeholder={field.required ? "Required" : "Optional"}
                                  onChange={(event) =>
                                    updateDraft(connector.slug, {
                                      config_json: {
                                        ...configJson,
                                        [field.key]: event.target.value,
                                      },
                                    })
                                  }
                                />
                              </label>
                            ))
                          ) : (
                            <div className="rounded-2xl border border-border/70 bg-background/72 px-4 py-4 text-sm text-foreground/68">
                              This connector does not need credentials.
                            </div>
                          )}
                        </div>
                      </div>

                      <Separator className="my-5" />

                      {!syncEnabled ? (
                        <p className="mb-4 text-sm leading-7 text-foreground/68">
                          {connector.mode === "partner_scaffold"
                            ? "This connector is production scaffolding for partner credentials and docs. Live ingestion is not implemented yet."
                            : "This connector is configured through another control surface."}
                        </p>
                      ) : null}

                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          className="rounded-2xl"
                          disabled={busyKey === `save:${connector.slug}`}
                          onClick={() => void saveConnector(connector)}
                        >
                          <Save className="mr-2 size-4" />
                          Save settings
                        </Button>
                        <Button
                          variant="outline"
                          className="rounded-2xl"
                          disabled={busyKey === `sync:${connector.slug}` || !syncEnabled}
                          onClick={() => void syncConnector(connector.slug)}
                        >
                          <Cable className="mr-2 size-4" />
                          {syncLabel}
                        </Button>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>

            <aside className="app-panel-dark px-5 py-5 xl:sticky xl:top-28 xl:h-fit">
              {discoveryControl ? (
                <div className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                  <p className="app-kicker text-slate-300">Connector lane</p>
                  <div className="mt-4 grid gap-4">
                    <label className="block space-y-2 text-sm font-medium text-white">
                      Primary discovery provider
                      <select
                        className="app-field border-white/10 bg-white/6 text-white"
                        value={String(
                          (connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined)?.mode ??
                            discoveryControl.config_json.mode ??
                            "partner",
                        )}
                        onChange={(event) =>
                          updateDraft("discovery_control", {
                            config_json: {
                              ...(((connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined) ??
                                discoveryControl.config_json) as Record<string, unknown>),
                              mode: event.target.value,
                            },
                          })
                        }
                      >
                        <option value="partner">Partner feeds</option>
                        <option value="tavily">Tavily research</option>
                        <option value="apify">Apify runtime</option>
                      </select>
                    </label>

                    <label className="block space-y-2 text-sm font-medium text-white">
                      Planner provider
                      <select
                        className="app-field border-white/10 bg-white/6 text-white"
                        value={String(
                          (connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined)?.planner_provider ??
                            discoveryControl.config_json.planner_provider ??
                            "ollama",
                        )}
                        onChange={(event) =>
                          updateDraft("discovery_control", {
                            config_json: {
                              ...(((connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined) ??
                                discoveryControl.config_json) as Record<string, unknown>),
                              planner_provider: event.target.value,
                            },
                          })
                        }
                      >
                        <option value="ollama">ollama</option>
                        <option value="azure_foundry">azure_foundry</option>
                        <option value="openai">openai</option>
                        <option value="openai_compatible">openai_compatible</option>
                      </select>
                    </label>

                    <label className="block space-y-2 text-sm font-medium text-white">
                      Planner model
                      <Input
                        className="border-white/10 bg-white/6 text-white"
                        value={String(
                          (connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined)?.planner_model ??
                            discoveryControl.config_json.planner_model ??
                            "",
                        )}
                        onChange={(event) =>
                          updateDraft("discovery_control", {
                            config_json: {
                              ...(((connectorMap.discovery_control?.config_json as Record<string, unknown> | undefined) ??
                                discoveryControl.config_json) as Record<string, unknown>),
                              planner_model: event.target.value,
                            },
                          })
                        }
                      />
                    </label>

                    <p className="text-sm leading-7 text-slate-300">
                      Partner feeds stay canonical. Tavily and Apify accept natural-language discovery prompts and normalize the results into structured job rows.
                    </p>

                    <Button
                      variant="outline"
                      className="rounded-2xl border-white/15 bg-white/6 text-white hover:bg-white/10"
                      disabled={busyKey === "save:discovery_control"}
                      onClick={() => void saveConnector(discoveryControl)}
                    >
                      <Save className="mr-2 size-4" />
                      Save discovery settings
                    </Button>
                  </div>
                </div>
              ) : null}

              <div className="mt-5">
                <p className="app-kicker text-slate-300">Ingestion visibility</p>
                <h2 className="mt-2 text-2xl font-semibold text-white">Recent runs</h2>
              </div>

              <div className="mt-4 space-y-3">
                {runs.length ? (
                  runs.map((run) => (
                    <article key={run.id} className="rounded-3xl border border-white/10 bg-white/6 px-4 py-4">
                      <div className="flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <Activity className="size-4 text-white" />
                          <p className="text-sm font-medium text-white">{run.source_name ?? "Unknown source"}</p>
                        </div>
                        <Badge className="border-0 bg-white/12 text-white">{run.status}</Badge>
                      </div>
                      <p className="mt-3 text-sm text-slate-300">
                        {run.upserted_count} upserted from {run.fetched_count} fetched
                      </p>
                      <p className="mt-2 text-xs text-slate-400">{new Date(run.started_at).toLocaleString()}</p>
                      {run.message ? <p className="mt-2 text-xs text-[#f4cfc4]">{run.message}</p> : null}
                    </article>
                  ))
                ) : (
                  <div className="app-empty border-white/10 bg-white/6 text-slate-300">No ingestion runs yet.</div>
                )}
              </div>
            </aside>
          </section>
        </>
      )}
    </AppShell>
  );
}
