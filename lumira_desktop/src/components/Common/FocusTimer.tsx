import { useEffect, useState } from "react";

export function FocusTimer() {
  const [minutes, setMinutes] = useState("25");
  const [deadline, setDeadline] = useState<number | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const valid = /^\d+$/.test(minutes) && Number(minutes) >= 1 && Number(minutes) <= 180;
  useEffect(() => {
    if (deadline === null) return;
    const tick = () => {
      const left = Math.max(0, deadline - Date.now());
      setRemaining(left);
      if (!left) setDeadline(null);
    };
    tick();
    const id = window.setInterval(tick, 250);
    return () => window.clearInterval(id);
  }, [deadline]);
  const running = deadline !== null;
  const seconds = Math.ceil((remaining ?? (valid ? Number(minutes) * 60000 : 0)) / 1000);
  const display = String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0");
  const finished = remaining === 0 && !running;
  return <section className="memory-results" aria-label="Focus timer">
    <h4>Focus timer</h4>
    <p>Runs only while this workspace is open. No background alarm or network request.</p>
    <label>Focus duration (minutes)<input type="number" min={1} max={180} value={minutes} disabled={running} onChange={e=>{setMinutes(e.target.value);setRemaining(null);}}/></label>
    <div style={{fontSize:"2rem",fontVariantNumeric:"tabular-nums"}} aria-label="Time remaining">{display}</div>
    <div aria-live="polite">{finished ? "Timer complete." : running ? "Timer running." : remaining !== null ? "Timer paused." : "Timer ready."}</div>
    <div className="entity-actions">
      {running ? <button type="button" onClick={()=>{setRemaining(Math.max(0,deadline-Date.now()));setDeadline(null);}}>Pause timer</button>
        : <button type="button" disabled={!valid} onClick={()=>{const left=remaining&&remaining>0?remaining:Number(minutes)*60000;setRemaining(left);setDeadline(Date.now()+left);}}>{remaining&&remaining>0?"Resume timer":"Start timer"}</button>}
      <button type="button" onClick={()=>{setDeadline(null);setRemaining(null);}}>Reset timer</button>
    </div>
  </section>;
}

