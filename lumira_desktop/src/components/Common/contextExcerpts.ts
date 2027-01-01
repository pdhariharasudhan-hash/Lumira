import type {JsonObject} from "../../api/client";
const LIMIT=262144;
export type Excerpt={title:string,text:string,kind:"project"|"conversation",position:number};
function bounded(text:string){if(text.length>LIMIT)throw new Error("File exceeds 256 KB preview limit.");}
export function parseContextExcerpts(text:string,format:"notes"|"chat"):Excerpt[]{
 bounded(text);
 let values:{text:string,title:string,kind:Excerpt["kind"]}[]=[];
 if(format==="notes"){
  values=text.replace(/\r\n/g,"\n").split(/\n\s*\n/).map((s,i)=>({title:"Note section "+(i+1),text:s.trim(),kind:"project"}));
 }else{
  let raw:unknown;
  try{raw=JSON.parse(text);}catch{throw new Error("Invalid JSON chat export.");}
  const entries=Array.isArray(raw)?raw:raw&&typeof raw==="object"?(raw as JsonObject).messages:null;
  if(!Array.isArray(entries))throw new Error("Choose a flat messages export (role and content). Other chat formats are not supported.");
  if(entries.length>500)throw new Error("Choose a smaller export with at most 500 messages.");
  values=entries.flatMap((row,i)=>{
   if(!row||typeof row!=="object"||Array.isArray(row))throw new Error("Invalid chat message.");
   const {role,content}=row as JsonObject;
   if(role!=="user"&&role!=="assistant")return [];
   if(typeof content!=="string")throw new Error("Only plain text chat messages are supported.");
   return [{title:"Chat "+(i+1)+" ("+role+")",text:content.trim(),kind:"conversation" as const}];
  });
 }
 const results:Excerpt[]=[];
 for(let i=0;i<values.length;i++){
  const item=values[i];
  if(!item.text)continue;
  // Preserve exact excerpt text; split long passages without inventing summaries.
  const chars=Array.from(item.text);
  for(let start=0;start<chars.length;start+=900){
   const part=chars.slice(start,start+900).join("").trim();
   if(part)results.push({title:item.title+(chars.length>900?" / part "+(start/900+1):""),text:part,kind:item.kind,position:results.length+1});
   if(results.length>500)throw new Error("Too many excerpts. Select a smaller file.");
  }
 }
 if(!results.length)throw new Error("No supported text excerpts found.");
 return results;
}
export function relevantExcerpts(excerpts:Excerpt[],query:string):Excerpt[]{
 const terms=query.toLowerCase().trim().split(/\s+/).filter(Boolean);
 return excerpts.filter(r=>terms.every(t=>(r.title+" "+r.text).toLowerCase().includes(t)));
}
export function reviewedExcerpts(excerpts:Excerpt[],selected:number[]):JsonObject[]{
 if(!selected.length||selected.length>30||new Set(selected).size!==selected.length)throw new Error("Select 1 to 30 excerpts.");
 return selected.map(position=>{
  const item=excerpts.find(r=>r.position===position);
  if(!item)throw new Error("Selected excerpt no longer exists.");
  return {kind:item.kind,title:item.title,text:item.text,historical:true};
 });
}
