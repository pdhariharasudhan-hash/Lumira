import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { LocalWorkbenchPanel } from "../components/Common/LocalWorkbenchPanel";

vi.mock("../api/client",()=>({api:{localWorkbench:vi.fn(),artifactContentUrl:(id:string)=>"/artifacts/"+id+"/content"}}));
beforeEach(()=>{vi.resetAllMocks();vi.spyOn(window,"confirm").mockReturnValue(true);});
afterEach(cleanup);
const pick=(value:string)=>fireEvent.change(screen.getByLabelText("Tool"),{target:{value}});
it("shows actual static findings and keeps job control explicit",async()=>{
  vi.mocked(api.localWorkbench).mockResolvedValueOnce({success:true,job:{id:"job-1",pid:123,state:"running"}}).mockResolvedValueOnce({success:true,job:{id:"job-1",pid:123,state:"completed",result:{executed:false,findings:[{kind:"optimization",line:2,message:"Duplicate import"}]}}});
  render(<LocalWorkbenchPanel/>);
  fireEvent.change(screen.getByLabelText("Python source"),{target:{value:"import math\nimport math"}});
  fireEvent.click(screen.getByRole("button",{name:"Start diagnostic job"}));
  expect(await screen.findByText(/Job status: running/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button",{name:"Refresh job"}));
  expect(await screen.findByText(/Duplicate import/)).toBeTruthy();
  expect(screen.getByText(/submitted code was not executed/)).toBeTruthy();
});
it("persists a local draft without implying email delivery",async()=>{
  vi.mocked(api.localWorkbench).mockResolvedValueOnce({success:true,item:{id:"mail-1"}}).mockResolvedValueOnce({success:true,items:[{id:"mail-1",state:"draft",to:"study@example.invalid",subject:"Study plan",body:"Review notes"}]});
  render(<LocalWorkbenchPanel/>);pick("mail");
  fireEvent.change(screen.getByLabelText("Draft subject"),{target:{value:"Study plan"}});
  fireEvent.change(screen.getByLabelText("Draft body"),{target:{value:"Review notes"}});
  fireEvent.click(screen.getByRole("button",{name:"Save draft"}));
  expect((await screen.findByRole("status")).textContent).toBe("Draft saved locally, not sent.");
  expect(await screen.findByText("Study plan")).toBeTruthy();
});
it("requires review before reusing a learned procedure",async()=>{
  vi.mocked(api.localWorkbench).mockResolvedValueOnce({success:true,items:[{id:"skill-1",title:"Revision checklist",active:true,steps:["Read","Recall"]}]}).mockResolvedValueOnce({success:true,workflow:{workflow_id:"new-plan"},executed:false});
  render(<LocalWorkbenchPanel/>);pick("skills");
  fireEvent.click(screen.getByRole("button",{name:"Refresh learned skills"}));
  fireEvent.click(await screen.findByRole("button",{name:"Reuse as workflow"}));
  expect((await screen.findByRole("status")).textContent).toContain("Pending workflow created");
  expect(api.localWorkbench).toHaveBeenLastCalledWith("/skills/skill-1/reuse","POST",{confirmed:true});
});
it("replays existing audio and resumes a saved voice conversation",async()=>{
  const turn={id:"turn-1",text:"Saved transcript",audio_available:true,audio_artifact_id:"audio-1"};
  vi.mocked(api.localWorkbench).mockResolvedValueOnce({success:true,items:[{id:"session-1",status:"paused",turns:[turn]}]}).mockResolvedValueOnce({success:true,session:{status:"active"},recording_started:false}).mockResolvedValueOnce({success:true,items:[{id:"session-1",status:"active",turns:[turn]}]});
  const {container}=render(<LocalWorkbenchPanel/>);pick("voice");
  fireEvent.click(screen.getByRole("button",{name:"Load voice conversations"}));
  expect(await screen.findByText("Saved transcript")).toBeTruthy();
  expect(container.querySelector("audio")?.getAttribute("src")).toBe("/artifacts/audio-1/content");
  fireEvent.click(screen.getByRole("button",{name:"Resume voice conversation"}));
  await waitFor(()=>expect(screen.getByRole("button",{name:"Pause voice conversation"})).toBeTruthy());
  expect(api.localWorkbench).toHaveBeenCalledWith("/voice/session-1/resume","POST",{confirmed:true});
});

it("does not claim static-only analysis for an unconfirmed result",async()=>{
  vi.mocked(api.localWorkbench).mockResolvedValue({success:true,job:{id:"job-1",pid:123,state:"completed",result:{executed:true,findings:[]}}});
  render(<LocalWorkbenchPanel/>);
  fireEvent.change(screen.getByLabelText("Python source"),{target:{value:"print(1)"}});
  fireEvent.click(screen.getByRole("button",{name:"Start diagnostic job"}));
  expect((await screen.findByRole("alert")).textContent).toContain("not confirmed as static analysis");
  expect(screen.queryByText(/submitted code was not executed/)).toBeNull();
});
it("refuses malformed local collection responses",async()=>{
  vi.mocked(api.localWorkbench).mockResolvedValue({success:true,items:null});
  render(<LocalWorkbenchPanel/>);pick("mail");
  fireEvent.click(screen.getByRole("button",{name:"Search local mail"}));
  expect((await screen.findByRole("alert")).textContent).toContain("collection response not confirmed");
});
