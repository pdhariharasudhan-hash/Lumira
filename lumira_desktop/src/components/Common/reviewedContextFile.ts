import type {JsonObject} from "../../api/client";
export function parseReviewedContextFile(text:string):JsonObject[]{
 if(text.length>262144)throw new Error("Context file exceeds the preview limit.");
 let value:unknown;
 try{value=JSON.parse(text);}catch{throw new Error("Select a valid JSON context file.");}
 const records=Array.isArray(value)?value:value&&typeof value==="object"&&(value as JsonObject).schema_version===1?(value as JsonObject).items:null;
 if(!Array.isArray(records)||records.length<1||records.length>30)throw new Error("Choose a file containing 1 to 30 reviewed context records.");
 const kinds=new Set(["conversation","goal","project","preference","habit","event","study"]);
 return records.map(record=>{
  if(!record||typeof record!=="object"||Array.isArray(record))throw new Error("Invalid context record.");
  const {kind,title,text}=record as JsonObject;
  if(typeof kind!=="string"||!kinds.has(kind)||typeof title!=="string"||!title.trim()||title.length>160||typeof text!=="string"||!text.trim()||text.length>2000)throw new Error("Each record needs a supported kind, title and bounded text.");
  return {kind,title,text,historical:true};
 });
}
