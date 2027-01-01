import { useRef, useState } from "react";
import { api, type JsonObject } from "../../api/client";
const categories = ["food", "transport", "education", "household", "leisure", "savings", "other"];
function localDate() {const now = new Date(); return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0,10);}
function formatAmount(value: unknown) {
  return typeof value === "number" && Number.isSafeInteger(value) ? (value / 100).toLocaleString("en-IN", {style: "currency", currency: "INR"}) : "Unavailable";
}
function paise(value: string) {
  if (!/^\d{1,7}(\.\d{1,2})?$/.test(value.trim())) return null;
  const [whole, fraction = ""] = value.trim().split(".");
  const amount = Number(whole) * 100 + Number(fraction.padEnd(2,"0"));
  return amount > 0 && amount <= 100000000 ? amount : null;
}
export function BudgetPanel() {
  const [month, setMonth] = useState(() => localDate().slice(0,7));
  const [day, setDay] = useState(localDate);
  const [kind, setKind] = useState("expense");
  const [category, setCategory] = useState("other");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [data, setData] = useState<JsonObject | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const pending = useRef(false);
  async function action(operation?: () => Promise<JsonObject>, message = "", selectedMonth = month) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setNotice("");
    let saved = false;
    try {
      if (operation) {
        const response = await operation();
        if (response.success !== true) throw new Error("Budget change not confirmed.");
        saved = true; setNotice(message); setAmount(""); setNote("");
      }
      const response = await api.monthlyBudget(selectedMonth);
      const budget = response.budget as JsonObject | undefined;
      if (response.success !== true || !budget || budget.currency !== "INR" || budget.month !== selectedMonth || !Array.isArray(budget.entries) || !["income_minor","expense_minor","balance_minor"].every(k => Number.isSafeInteger(budget[k]))) throw new Error("Budget response invalid.");
      setData(budget); setMonth(selectedMonth);
    } catch (failure) {setData(null); setError((saved ? "Entry saved, but refresh failed: " : "") + (failure instanceof Error ? failure.message : "Budget unavailable."));}
    finally {pending.current = false; setBusy(false);}
  }
  const entries = Array.isArray(data?.entries) ? data.entries as JsonObject[] : [];
  return <section className="goal-decomposition">
    <h3>Local personal budget</h3>
    <p>Record INR income and expenses manually. No bank accounts, payments, investment advice, or external services are connected. Avoid entering account numbers or other sensitive details.</p>
    <form className="goal-form" onSubmit={event => {event.preventDefault(); void action();}}>
      <label>Budget month<input type="month" value={month} required disabled={busy} onChange={event => {setMonth(event.target.value); setData(null);}}/></label>
      <button type="submit" disabled={busy}>Load budget</button>
    </form>
    <form className="goal-form" onSubmit={event => {
      event.preventDefault();
      const minor = paise(amount);
      if (minor === null || !day) {setError("Enter a valid positive rupee amount with up to two decimals."); return;}
      void action(() => api.addBudgetEntry({kind, amount_minor: minor, category, day, note}), "Budget entry saved.", day.slice(0,7));
    }}>
      <label>Entry type<select value={kind} disabled={busy} onChange={event => setKind(event.target.value)}><option value="expense">Expense</option><option value="income">Income</option></select></label>
      <label>Budget category<select value={category} disabled={busy} onChange={event => setCategory(event.target.value)}>{categories.map(value => <option key={value}>{value}</option>)}</select></label>
      <label>Amount in rupees<input inputMode="decimal" required value={amount} disabled={busy} onChange={event => setAmount(event.target.value)}/></label>
      <label>Entry date<input type="date" required value={day} disabled={busy} onChange={event => setDay(event.target.value)}/></label>
      <input aria-label="Budget note" maxLength={300} value={note} disabled={busy} onChange={event => setNote(event.target.value)}/>
      <button type="submit" disabled={busy || !amount || !day}>Save budget entry</button>
    </form>
    {notice && <p role="status">{notice}</p>}{error && <p role="alert">{error}</p>}
    {data && <section><p>Income: {formatAmount(data.income_minor)} · Expenses: {formatAmount(data.expense_minor)} · Recorded balance: {formatAmount(data.balance_minor)}</p>
      <p>{String(data.entry_count)} entries. Balance reflects only recorded amounts.</p>
      {data.truncated === true && <p>Showing the latest 200 entries; totals include all matching entries.</p>}
      {entries.map(entry => <article key={String(entry.entry_id)}><strong>{String(entry.category)}: {formatAmount(entry.amount_minor)}</strong><p>{String(entry.kind)} · {String(entry.day)} · {String(entry.status)}</p>
        <p>{String(entry.note ?? "")}</p>{entry.status === "active" && <button type="button" disabled={busy} onClick={() => void action(() => api.voidBudgetEntry(String(entry.entry_id)), "Entry excluded from totals.")}>Void {String(entry.category)} entry</button>}
      </article>)}
    </section>}
  </section>;
}
