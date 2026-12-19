import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
const rows=(v:unknown):JsonObject[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)):[];
export function V9PracticeSessionPanel(){
 const [subject,setSubject]=useState(""),[limit,setLimit]=useState(5),[plan,setPlan]=useState<JsonObject|null>(null),[answers,setAnswers]=useState<Record<string,string>>({}),[index,setIndex]=useState(0),[result,setResult]=useState<JsonObject|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError("");try{await fn();}catch(e){setError(e instanceof Error?e.message:"Practice unavailable.");}finally{pending.current=false;setBusy(false);}}
 const questions=rows(plan?.questions),current=questions[index],complete=questions.length>0&&questions.every(q=>answers[String(q.id)]?.trim());
 function reset(){setPlan(null);setAnswers({});setIndex(0);setResult(null);}
 return <section className="goal-decomposition"><h3>Practice session</h3><p>Choose a short set of saved review cards. Answers are checked together only when you choose to submit. This is not a timed exam or a prediction of ability.</p><fieldset disabled={busy}>
 <label>Practice subject (optional)<input value={subject} maxLength={80} onChange={e=>{setSubject(e.target.value);reset();}}/></label>
 <label>Number of practice cards<input type="number" min={1} max={12} value={limit} onChange={e=>{setLimit(Number(e.target.value));reset();}}/></label>
 <button disabled={!Number.isInteger(limit)||limit<1||limit>12} onClick={()=>void run(async()=>{reset();setPlan(await api.v9Tools("/practice?limit="+limit+(subject.trim()?"&subject="+encodeURIComponent(subject.trim()):"")));})}>Prepare practice session</button>
 {plan&&!questions.length&&<p>No matching saved cards.</p>}
 {current&&!result&&<><p>Card {index+1} of {questions.length}</p><h4>{String(current.subject)}: {String(current.question)}</h4><label>Your practice response<textarea maxLength={500} value={answers[String(current.id)]??""} onChange={e=>setAnswers(old=>({...old,[String(current.id)]:e.target.value}))}/></label>
 <button disabled={index===0} onClick={()=>setIndex(i=>i-1)}>Previous card</button><button disabled={index>=questions.length-1} onClick={()=>setIndex(i=>i+1)}>Next card</button>
 <button disabled={!complete} onClick={()=>{if(window.confirm("Check these responses and save your practice results?"))void run(async()=>setResult(await api.v9Tools("/practice","POST",{preview_token:plan?.preview_token,responses:questions.map(q=>({id:q.id,revision:q.revision,response:answers[String(q.id)]})),confirmed:true})));}}>Check and save session</button>
 <button onClick={reset}>Discard session</button></>}
 {result&&<div role="status"><p>{String(result.matched)} of {String(result.attempts)} responses matched saved answers.</p>{rows(result.results).map(r=><article key={String(r.id)}><strong>{String(r.question)}</strong><p>{String(r.feedback)}</p><p>Saved answer: {String(r.reference_answer)}</p></article>)}<p>{String(result.scope)}</p></div>}
 </fieldset>{error&&<p role="alert">{error}</p>}</section>;
}
