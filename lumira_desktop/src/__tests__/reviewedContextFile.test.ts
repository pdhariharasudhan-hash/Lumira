import {expect,it} from "vitest";
import {parseReviewedContextFile} from "../components/Common/reviewedContextFile";
it("accepts selected summaries and exported records without carrying automatic recall or IDs",()=>{
 const record={kind:"study",title:"Topic",text:"Review fractions",recall:true,historical:false,id:"old",project_id:"other"};
 const expected=[{kind:"study",title:"Topic",text:"Review fractions",historical:true}];
 expect(parseReviewedContextFile(JSON.stringify([record]))).toEqual(expected);
 expect(parseReviewedContextFile(JSON.stringify({schema_version:1,items:[record]}))).toEqual(expected);
});
it("rejects unsupported formats and oversize records rather than truncating",()=>{
 for(const x of ["{",JSON.stringify({messages:[]}),JSON.stringify([]),JSON.stringify([{kind:"unknown",title:"T",text:"X"}]),JSON.stringify([{kind:"study",title:"T",text:"x".repeat(2001)}])," ".repeat(262145)])expect(()=>parseReviewedContextFile(x)).toThrow();
});
