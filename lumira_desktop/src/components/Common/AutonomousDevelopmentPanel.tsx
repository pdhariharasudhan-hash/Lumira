import { useCallback, useEffect, useState } from "react";
import { api, type JsonObject } from "../../api/client";

type LocalWorkerStatus = JsonObject & {
  worker?: JsonObject;
  process_alive?: boolean;
  sandbox?: JsonObject;
  events?: unknown[];
};

type DevelopmentStatus = JsonObject & {
  execution_available?: boolean;
  execution_blockers?: string[];
  sandbox?: { available?: boolean; provider?: string; reason?: string };
  resources?: {
    resource_pressure?: string;
    memory?: { available_gib?: number; total_gib?: number; source?: string };
  };
  active_program?: JsonObject | null;
  next_ready_task?: JsonObject | null;
};

function record(value: unknown): JsonObject {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as JsonObject
    : {};
}

function stringValue(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function numberValue(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function AutonomousDevelopmentPanel() {
  const [status, setStatus] = useState<DevelopmentStatus | null>(null);
  const [workerStatus, setWorkerStatus] = useState<LocalWorkerStatus | null>(null);
  const [goal, setGoal] = useState("Audit Lumira and identify the next highest-priority verified improvement.");
  const [audit, setAudit] = useState<JsonObject | null>(null);
  const [busy, setBusy] = useState<"status" | "audit" | "plan" | "execute" | "worker" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    setBusy("status");
    setError("");
    try {
      const response = await api.developmentStatus();
      if (response.success !== true) throw new Error("Development status was not confirmed by the backend.");
      setStatus(response as DevelopmentStatus);
      try {
        setWorkerStatus(await api.localDevelopmentWorkerStatus() as LocalWorkerStatus);
      } catch {
        setWorkerStatus(null);
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Development status is unavailable.");
      setStatus(null);
    } finally {
      setBusy(current => current === "status" ? null : current);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function runAudit() {
    if (busy || !goal.trim()) return;
    setBusy("audit");
    setError("");
    setNotice("");
    try {
      const response = await api.developmentAudit({goal: goal.trim(), confirmed: true});
      const result = record(response.audit);
      if (response.success !== true || !result || typeof result.file_count !== "number") {
        throw new Error("Repository audit did not return a valid result.");
      }
      setAudit(result);
      setNotice("Read-only repository audit completed. No code was changed or executed.");
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Repository audit failed.");
    } finally {
      setBusy(null);
    }
  }

  async function savePlan() {
    if (busy || !goal.trim()) return;
    if (!window.confirm("Save a development plan from the latest repository audit? This stores a queue only; it does not edit or execute code.")) return;
    setBusy("plan");
    setError("");
    setNotice("");
    try {
      const response = await api.developmentPlan({goal: goal.trim(), confirmed: true});
      const program = record(response.program);
      if (response.success !== true || typeof program.program_id !== "string") {
        throw new Error("Development plan was not confirmed as saved.");
      }
      setNotice("Development queue saved. Task execution remains separately gated.");
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Development plan could not be saved.");
    } finally {
      setBusy(null);
    }
  }

  async function executeNext() {
    if (busy || status?.execution_available !== true) return;
    const program = record(status.active_program);
    const task = record(status.next_ready_task);
    if (typeof program.program_id !== "string" || typeof task.task_id !== "string") return;
    if (!window.confirm("Request the next development task? This requires Main Brain authorization, explicit code.execute permission, and a ready Windows Sandbox. The request will be rejected if any gate is unavailable.")) return;

    setBusy("execute");
    setError("");
    setNotice("");
    try {
      const response = await api.developmentExecuteNext({
        program_id: program.program_id,
        task_id: task.task_id,
        confirmed: true,
      });
      if (response.success !== true) throw new Error("Development task did not complete successfully.");
      setNotice("Development task returned success from the backend. Refreshing persisted status.");
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Development task execution was blocked or failed.");
      await refresh();
    } finally {
      setBusy(null);
    }
  }

  useEffect(() => {
    const state = stringValue(record(workerStatus?.worker).status);
    if (!["starting", "running", "pause_requested", "paused", "resuming", "stop_requested"].includes(state)) return;
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => window.clearInterval(timer);
  }, [workerStatus, refresh]);

  async function startLocalWorker(
    mode: "full_development" | "remaining_features" | "fix_bugs" | "test_application" | "prepare_release",
    label: string,
  ) {
    if (busy) return;
    if (!window.confirm(
      `${label}? Lumira will start a separate local Windows process with a persistent queue and a three-hour deadline. It can continue after this desktop client closes. Code changes and tests remain blocked without code.execute permission and a ready Windows Sandbox.`,
    )) return;
    setBusy("worker");
    setError("");
    setNotice("");
    try {
      const response = await api.startLocalDevelopmentWorker({
        mode,
        duration_seconds: 10800,
        confirmed: true,
      });
      if (response.success !== true) throw new Error("The local worker did not confirm startup.");
      const worker = record(response.worker);
      setNotice(`Local worker process started (PID ${String(worker.pid ?? "pending")}); its three-hour deadline is persisted on this laptop.`);
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The detached local worker could not start.");
    } finally {
      setBusy(null);
    }
  }

  async function rollbackLocalWorker() {
    if (busy) return;
    if (!window.confirm("Roll back the most recent local development checkpoint? This only changes the worker's isolated Git worktree/branch; the primary Lumira repository and its personal data are not modified.")) return;
    setBusy("worker");
    setError("");
    setNotice("");
    try {
      const response = await api.rollbackLocalDevelopmentWorker({confirmed: true});
      if (response.success !== true) throw new Error("Isolated checkpoint rollback was not confirmed.");
      const rollback = record(response.rollback);
      setNotice(stringValue(rollback.message, "The latest isolated development checkpoint was rolled back."));
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The isolated worker checkpoint could not be rolled back.");
    } finally {
      setBusy(null);
    }
  }

  async function controlLocalWorker(action: "pause" | "resume" | "stop") {
    if (busy) return;
    const message = action === "pause"
      ? "Pause the local development worker at the next safe task boundary?"
      : action === "resume"
        ? "Resume the persisted local development run without resetting its deadline?"
        : "Stop the local worker at the next safe task boundary? In-flight Sandbox cleanup will complete first.";
    if (!window.confirm(message)) return;
    setBusy("worker");
    setError("");
    setNotice("");
    try {
      const input = {confirmed: true};
      const response = action === "pause"
        ? await api.pauseLocalDevelopmentWorker(input)
        : action === "resume"
          ? await api.resumeLocalDevelopmentWorker(input)
          : await api.stopLocalDevelopmentWorker(input);
      if (response.success !== true && !response.worker) throw new Error(`Local worker ${action} was not confirmed.`);
      setNotice(`Local worker ${action} request persisted.`);
      await refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : `Local worker ${action} failed.`);
    } finally {
      setBusy(null);
    }
  }

  const worker = record(workerStatus?.worker);
  const workerState = stringValue(worker.status, "idle");
  const workerAlive = workerStatus?.process_alive === true;
  const workerActive = workerAlive && ["starting", "running", "pause_requested", "paused", "resuming", "stop_requested"].includes(workerState);
  const workerEvents = Array.isArray(workerStatus?.events) ? workerStatus.events.slice(-8).reverse() : [];
  const sandbox = record(status?.sandbox);
  const resources = record(status?.resources);
  const memory = record(resources.memory);
  const program = record(status?.active_program);
  const task = record(status?.next_ready_task);
  const blockers = Array.isArray(status?.execution_blockers)
    ? status.execution_blockers.filter((item): item is string => typeof item === "string")
    : [];
  const counts = record(program.task_counts);
  const available = numberValue(memory.available_gib);
  const total = numberValue(memory.total_gib);
  const auditFindings = Array.isArray(audit?.findings) ? audit.findings : [];

  return <section className="settings-capability-status" aria-label="Autonomous development engine">
    <div className="workspace-page-heading">
      <div>
        <span className="eyebrow">LUMIRA BUILDER · CONTROLLED DEVELOPMENT</span>
        <h3>Autonomous development queue</h3>
        <p>Inspect and plan from repository evidence. Source changes are applied only by an explicitly requested task after Main Brain, permission and OS Sandbox checks.</p>
      </div>
      <button className="secondary-action" type="button" disabled={busy !== null} onClick={() => void refresh()}>
        {busy === "status" ? "Refreshing…" : "Refresh status"}
      </button>
    </div>

    <div className="metric-strip">
      <span>Sandbox: {sandbox.available === true ? "Ready" : "Blocked"}</span>
      <span>RAM: {available === null ? "Unavailable" : `${available.toFixed(2)} GiB free`}{total === null ? "" : ` / ${total.toFixed(1)} GiB`}</span>
      <span>Pressure: {stringValue(resources.resource_pressure, "unknown")}</span>
      <span>Code execution: {status?.execution_available === true ? "Permitted by current gates" : "Disabled"}</span>
    </div>

    {sandbox.available !== true && <p role="status">Execution is fail-closed: {stringValue(sandbox.reason, "Windows Sandbox readiness is unavailable")}. No generated code will run from this panel until the actual OS Sandbox provider reports ready.</p>}
    {blockers.length > 0 && <ul>{blockers.map(item => <li key={item}>{item.replaceAll("_", " ")}</li>)}</ul>}

    <section className="memory-results" aria-label="Detached local development worker">
      <div className="workspace-page-heading">
        <div>
          <span className="eyebrow">LOCAL PROCESS · PERSISTENT SCHEDULER</span>
          <h4>Independent development worker</h4>
          <p>Runs as a separate Windows process with a SQLite-backed deadline, queue pointer, heartbeat and event journal. Closing this desktop client does not own the worker process.</p>
        </div>
        <span className="status-pill">{workerAlive ? workerState.replaceAll("_", " ") : workerState === "idle" ? "Not started" : `${workerState} · process not running`}</span>
      </div>
      <div className="metric-strip">
        <span>PID: {workerAlive ? String(worker.pid ?? "starting") : "—"}</span>
        <span>Process: {workerAlive ? "Alive" : "Stopped / unavailable"}</span>
        <span>Deadline: {stringValue(worker.deadline_at, "Not set")}</span>
        <span>Program: {stringValue(worker.program_id, "Not queued")}</span>
        <span>Branch: {stringValue(worker.branch_name, "Not created")}</span>
        <span>Checkpoint: {stringValue(worker.last_checkpoint, "No commit yet")}</span>
      </div>
      {stringValue(worker.worktree_path) && <p>Isolated worktree: <code>{stringValue(worker.worktree_path)}</code></p>}
      {stringValue(worker.base_commit) && <p>Run base commit: <code>{stringValue(worker.base_commit)}</code></p>}
      {stringValue(worker.stop_reason) && <p>Current gate: {stringValue(worker.stop_reason).replaceAll("_", " ")}</p>}
      {stringValue(worker.last_error) && <p role="alert">Last worker error: {stringValue(worker.last_error)}</p>}
      <div className="entity-actions">
        <button className="primary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("full_development", "Start full Lumira development")}>START FULL DEVELOPMENT</button>
        <button className="secondary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("full_development", "Develop for three hours")}>DEVELOP FOR 3 HOURS</button>
        <button className="secondary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("remaining_features", "Complete remaining feature-matrix modules")}>COMPLETE REMAINING FEATURES</button>
        <button className="secondary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("fix_bugs", "Fix detected repository defects")}>FIX ALL DETECTED BUGS</button>
        <button className="secondary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("test_application", "Test the entire application")}>TEST ENTIRE APPLICATION</button>
        <button className="secondary-action" type="button" disabled={busy !== null || workerActive} onClick={() => void startLocalWorker("prepare_release", "Prepare an updated release")}>PREPARE UPDATED RELEASE</button>
      </div>
      <div className="entity-actions">
        {workerActive && workerState !== "paused" && <button className="secondary-action" type="button" disabled={busy !== null} onClick={() => void controlLocalWorker("pause")}>PAUSE</button>}
        {["paused", "crashed", "failed"].includes(workerState) && <button className="secondary-action" type="button" disabled={busy !== null} onClick={() => void controlLocalWorker("resume")}>RESUME</button>}
        {(workerActive || workerState === "crashed") && <button className="secondary-action" type="button" disabled={busy !== null} onClick={() => void controlLocalWorker("stop")}>STOP</button>}
        {["paused", "crashed", "stopped", "failed", "completed", "deadline_reached"].includes(workerState) && Boolean(stringValue(worker.base_commit)) && Boolean(stringValue(worker.last_checkpoint)) && worker.last_checkpoint !== worker.base_commit && <button className="secondary-action" type="button" disabled={busy !== null} onClick={() => void rollbackLocalWorker()}>ROLL BACK LAST CHECKPOINT</button>}
      </div>
      <small>Each run edits a dedicated local Git worktree/branch, never the owner's primary working tree. Queue and checkpoints are persisted locally. The worker only edits or runs project code when code.execute permission is granted, Main Brain authorizes the specific task, host resource pressure is normal and the real Windows Sandbox reports ready. No host-side fallback is enabled.</small>
      {workerEvents.length > 0 && <details>
        <summary>Recent local worker log ({workerEvents.length} entries)</summary>
        <div className="entity-list">
          {workerEvents.map((raw, index) => {
            const event = record(raw);
            return <article className="entity-row" key={stringValue(event.event_id, String(index))}>
              <div className="entity-copy">
                <strong>{stringValue(event.event, "worker event").replaceAll("_", " ")}</strong>
                <span>{stringValue(event.message)}</span>
                <small>{stringValue(event.created_at)} · {stringValue(event.level, "info")}</small>
              </div>
            </article>;
          })}
        </div>
      </details>}
    </section>

    <label htmlFor="development-goal">Development objective</label>
    <textarea id="development-goal" rows={3} maxLength={10000} value={goal} disabled={busy !== null} onChange={event => setGoal(event.target.value)} />
    <div className="entity-actions">
      <button className="secondary-action" type="button" disabled={busy !== null || !goal.trim()} onClick={() => void runAudit()}>
        {busy === "audit" ? "Auditing…" : "Audit repository"}
      </button>
      <button className="primary-action" type="button" disabled={busy !== null || !goal.trim()} onClick={() => void savePlan()}>
        {busy === "plan" ? "Saving plan…" : "Create development plan"}
      </button>
    </div>

    {Boolean(stringValue(program.program_id)) && <section className="memory-results">
      <h4>Active development program</h4>
      <p>{stringValue(program.goal)}</p>
      <div className="metric-strip">
        <span>{String(program.task_count ?? 0)} tasks</span>
        <span>{String(counts.planned ?? 0)} planned</span>
        <span>{String(counts.in_progress ?? 0)} running</span>
        <span>{String(counts.completed ?? 0)} completed</span>
        <span>{String(counts.blocked ?? 0)} blocked</span>
      </div>
      {Array.isArray(program.tasks) && <div className="entity-list">
        {program.tasks.map(raw => {
          const item = record(raw);
          return <article className="entity-row" key={stringValue(item.task_id)}>
            <div className="entity-copy">
              <strong>{stringValue(item.objective, "Untitled task")}</strong>
              <small>{stringValue(item.status, "unknown")} · priority {String(item.priority ?? 0)} · {Array.isArray(item.dependencies) ? item.dependencies.length : 0} prerequisite(s)</small>
            </div>
          </article>;
        })}
      </div>}
      {status?.execution_available === true && Boolean(stringValue(task.task_id))
        ? <div className="entity-actions">
            <span>Next ready: {stringValue(task.objective)}</span>
            <button className="primary-action" type="button" disabled={busy !== null} onClick={() => void executeNext()}>
              {busy === "execute" ? "Requesting…" : "Execute next task"}
            </button>
          </div>
        : <p>No execution action is enabled. A dependency-ready task and every safety gate must be present.</p>}
    </section>}

    {audit && <section className="memory-results">
      <h4>Last repository audit</h4>
      <div className="metric-strip">
        <span>{String(audit.file_count ?? 0)} files inspected</span>
        <span>{auditFindings.length} findings returned</span>
        <span>{audit.completion_ready === true ? "Audit ready" : "Acceptance incomplete"}</span>
      </div>
      {auditFindings.length > 0
        ? <ul>{auditFindings.map((raw, index) => {
            const finding = record(raw);
            return <li key={`${stringValue(finding.path)}-${index}`}>
              <strong>{stringValue(finding.objective, "Unspecified finding")}</strong>
              <small> · {stringValue(finding.path, "repository")}</small>
            </li>;
          })}</ul>
        : <p>No actionable findings were returned by the bounded audit.</p>}
      <p>{Array.isArray(audit.completion_blockers) ? audit.completion_blockers.map(String).join(" ") : "Completion remains evidence-gated."}</p>
      <small>Audit is read-only. It did not run repository tests, apply patches, or validate a production build.</small>
    </section>}

    {error && <div className="workspace-alert error" role="alert">{error}</div>}
    {notice && <p role="status">{notice}</p>}
  </section>;
}
