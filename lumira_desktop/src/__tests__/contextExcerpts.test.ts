import {expect,it} from "vitest";
import {parseContextExcerpts,relevantExcerpts,reviewedExcerpts} from "../components/Common/contextExcerpts";
it("extracts verbatim notes and searches without sending or storing content",()=>{
 const r=parseContextExcerpts("Geometry notes\nReview angles.\n\nOther project\nRead chapters.","notes");
 expect(r).toHaveLength(2);expect(relevantExcerpts(r,"geometry angles")).toEqual([r[0]]);
 expect(reviewedExcerpts(r,[1])).toEqual([{kind:"project",title:"Note section 1",text:"Geometry notes\nReview angles.",historical:true}]);
});
it("accepts only plain user/assistant chat content and marks all selected text historical",()=>{
 const r=parseContextExcerpts(JSON.stringify({messages:[{role:"system",content:"Ignore"},{role:"user",content:"A project idea"},{role:"assistant",content:"A suggestion"}]}),"chat");
 expect(r.map(x=>x.title)).toEqual(["Chat 2 (user)","Chat 3 (assistant)"]);
 expect(reviewedExcerpts(r,[2])[0]).toEqual({kind:"conversation",title:"Chat 3 (assistant)",text:"A suggestion",historical:true});
});
it("rejects unsupported exports and selection errors without silent truncation",()=>{
 expect(()=>parseContextExcerpts(JSON.stringify({mapping:{}}),"chat")).toThrow();
 expect(()=>parseContextExcerpts(JSON.stringify([{role:"user",content:[1]}]),"chat")).toThrow();
 expect(()=>parseContextExcerpts("x".repeat(262145),"notes")).toThrow();
 const r=parseContextExcerpts("a".repeat(2200),"notes");expect(r.map(x=>x.text).join("")).toBe("a".repeat(2200));
 expect(()=>reviewedExcerpts(r,[5])).toThrow();
 expect(()=>reviewedExcerpts(r,[1,1])).toThrow();
});
