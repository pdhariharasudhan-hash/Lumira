import {useRef, useState} from "react";
import {api, type JsonObject} from "../../api/client";
const operations = ["agent.dispatch", "workflow.run", "code.execute"] as const;
type PermissionView = Record<string, {enabled: boolean}>;
function parsePermissions(input: unknown): PermissionView {
  if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("Permission state not confirmed.");
  const object = input as JsonObject;
  const result: PermissionView = {};
  for (const key of operations) {
    const record = object[key];
    if (!record || typeof record !== "object" || Array.isArray(record) || typeof (record as JsonObject).enabled !== "boolean") throw new Error("Permission state not confirmed.");
    result[key] = {enabled: (record as JsonObject).enabled === true};
  }
  return result;
}
export function PermissionSafetyPanel() {
  const [permissions,setPermissions] = useState<PermissionView|null>(null);
  const [busy,setBusy] = useState(false);
  const [confirm,setConfirm] = useState(false);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const pending = useRef(false);
  async function action(revoke = false) {
    if (pending.current || (revoke && !confirm)) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    let revoked = false;
    try {
      if (revoke) {
        const result = await api.revokeAutonomyPermissions();
        if (result.success !== true) throw new Error("Revocation not confirmed.");
        revoked = true; setConfirm(false);
      }
      const status = await api.autonomyPermissions();
      if (status.success !== true) throw new Error("Permission state not confirmed.");
      const value = parsePermissions(status.permissions);
      setPermissions(value);
      if (revoked && Object.values(value).some(item => item.enabled)) throw new Error("One or more permissions remain enabled.");
      if (revoked) setNotice("Autonomous permissions revoked. This does not stop already running work.");
    } catch (failure) {setPermissions(null);setError((revoked ? "Revocation saved; refresh failed. " : "") + (failure instanceof Error ? failure.message : "Permission state unavailable."));}
    finally {pending.current = false; setBusy(false);}
  }
  return <section className="goal-decomposition">
    <h3>Autonomous permission safety</h3>
    <p>Inspect existing permissions and revoke them explicitly. This panel cannot grant permissions or authorize actions.</p>
    <button type="button" disabled={busy} onClick={() => void action()}>Check autonomous permissions</button>
    {permissions && Object.entries(permissions).map(([name, value]) => <p key={name}>{name}: {value.enabled === true ? "Enabled" : "Disabled"}</p>)}
    <label><input type="checkbox" checked={confirm} disabled={busy} onChange={event => setConfirm(event.target.checked)}/>Confirm revoke all autonomous permissions</label>
    <button type="button" disabled={busy || !confirm} onClick={() => void action(true)}>Revoke all autonomous permissions</button>
    {notice && <p role="status">{notice}</p>}{error && <p role="alert">{error}</p>}
  </section>;
}
