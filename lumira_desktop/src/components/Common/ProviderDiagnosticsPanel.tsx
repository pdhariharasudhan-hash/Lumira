import { useEffect, useRef, useState } from "react";
import { api } from "../../api/client";

type ProviderState = {
  registered: boolean;
  configured: boolean;
  availability?: string;
  implementation?: string;
  execution_mode?: string;
  model?: string;
};

function record(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function providerState(value: unknown): ProviderState {
  const item = record(value);
  return {
    registered: item.registered === true,
    configured: item.configured === true,
    availability: typeof item.availability === "string" ? item.availability : undefined,
    implementation: typeof item.implementation === "string" ? item.implementation : undefined,
    execution_mode: typeof item.execution_mode === "string" ? item.execution_mode : undefined,
    model: typeof item.model === "string" ? item.model : undefined,
  };
}

export function ProviderDiagnosticsPanel() {
  const [providers, setProviders] = useState<Record<string, ProviderState>>({});
  const [configuredButUnregistered, setConfiguredButUnregistered] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const generation = useRef(0);

  async function refresh() {
    const token = ++generation.current;
    setLoading(true);
    setLoaded(false);
    setError("");
    try {
      const response = await api.providerStatus();
      if (token !== generation.current) return;
      if (!response.providers || typeof response.providers !== "object" || Array.isArray(response.providers)) throw new Error("Provider configuration response not confirmed.");
      const rawProviders = record(response.providers);
      if (Object.values(rawProviders).some(value => typeof record(value).registered !== "boolean" || typeof record(value).configured !== "boolean")) throw new Error("Provider registration state not confirmed.");
      const normalized: Record<string, ProviderState> = Object.create(null);
      for (const [name, value] of Object.entries(rawProviders)) normalized[name] = providerState(value);
      setProviders(normalized);
      setConfiguredButUnregistered(Array.isArray(response.configured_but_unregistered)
        ? response.configured_but_unregistered.filter((item): item is string => typeof item === "string")
        : []);
      setLoaded(true);
    } catch (cause) {
      if (token === generation.current) {
        setProviders({}); setConfiguredButUnregistered([]); setLoaded(false);
        setError(cause instanceof Error ? cause.message : "Provider diagnostics could not be loaded.");
      }
    } finally {
      if (token === generation.current) setLoading(false);
    }
  }

  useEffect(() => {
    const gen = generation;
    void refresh();
    return () => { gen.current++; };
  }, []);

  const names = Object.keys(providers).sort((left, right) => left.localeCompare(right));
  const registeredCount = names.filter((name) => providers[name].registered).length;
  const visible = names.filter(name => (filter === "all" || (filter === "registered" ? providers[name].registered : !providers[name].registered)) && (name.replaceAll("_"," ") + " " + (providers[name].model ?? "")).toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <section className="settings-capability-status" aria-labelledby="provider-diagnostics-title">
      <div className="workspace-page-heading">
        <div>
          <h3 id="provider-diagnostics-title">Provider diagnostics</h3>
          <p>Registration and configuration only. This check does not download models or contact external providers.</p>
        </div>
        <button className="secondary-action" type="button" disabled={loading} onClick={() => void refresh()}>
          {loading ? "Checking…" : "Refresh providers"}
        </button>
      </div>
      {error && <p role="alert">Provider status failed: {error}</p>}
      {!loaded && loading && <p role="status">Loading provider configuration…</p>}
      {loaded && <>
        <div className="metric-strip">
          <span>{registeredCount} registered</span>
          <span>{names.length - registeredCount} not registered</span>
          <span>{configuredButUnregistered.length} configuration issue(s)</span>
        </div>
        {configuredButUnregistered.length > 0 && <p role="status">Enabled but not registered: {configuredButUnregistered.join(", ")}. Check provider credentials, optional dependencies, and local setup.</p>}
        <div className="entity-actions"><label>Find provider<input value={search} onChange={event=>setSearch(event.target.value)} placeholder="Name or model"/></label><label>Registration filter<select value={filter} onChange={event=>setFilter(event.target.value)}><option value="all">All</option><option value="registered">Registered</option><option value="unregistered">Not registered</option></select></label></div>
        {visible.length===0&&<p>No matching providers.</p>}
        <div className="entity-list">
          {visible.map((name) => {
            const provider = providers[name];
            const state = provider.registered ? "Registered" : provider.configured ? "Enabled, not registered" : "Not configured";
            return <article className="entity-row" key={name}>
              <div className="entity-copy">
                <strong>{name.replaceAll("_", " ")}</strong>
                <span>{provider.implementation ?? "No provider implementation registered"}</span>
                <small>{provider.model ? `Model: ${provider.model} · ` : ""}{provider.execution_mode ? `Mode: ${provider.execution_mode.replaceAll("_", "/")}` : "Mode not reported"} · State: {provider.availability ?? "not checked"}</small>
              </div>
              <span className="status-pill">{state}</span>
            </article>;
          })}
        </div>
      </>}
    </section>
  );
}
