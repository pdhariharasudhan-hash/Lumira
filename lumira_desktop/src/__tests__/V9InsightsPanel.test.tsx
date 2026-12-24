import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {AdaptiveStudyPanel,ProductivityInsightPanel,WorkflowFeedbackPanel,EvidenceTypePanel,ProjectIdeaPanel} from "../components/Common/V9InsightsPanel";
vi.mock("../api/client",()=>({api:{v9Insights:vi.fn(),v9Skills:vi.fn(),projectWorkshop:vi.fn(),v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("reveals a generated explanation only on request",async()=>{
 vi.mocked(api.v9Insights).mockResolvedValue({suggested_topic:"fractions",areas:[],exercise:{question:"1/2 + 1/3",answer:"5/6",explanation:"Common denominator"}});
 render(<AdaptiveStudyPanel/>);fireEvent.click(screen.getByRole("button",{name:"Generate reviewed practice"}));await screen.findByText("1/2 + 1/3");
 expect(screen.queryByText("Answer: 5/6")).toBeNull();fireEvent.click(screen.getByRole("button",{name:"Reveal answer and explanation"}));expect(screen.getByText("Answer: 5/6")).toBeTruthy();
});
it("shows actual recorded ready steps",async()=>{
 vi.mocked(api.v9Insights).mockResolvedValue({workflow_records_scanned:1,ready_steps:[{task_id:"t",title:"Read notes"}],suggestions:["Choose one step."]});
 render(<ProductivityInsightPanel/>);fireEvent.click(screen.getByRole("button",{name:"Analyze saved task history"}));expect(await screen.findByText("Read notes")).toBeTruthy();
});
it("saves feedback linked to a completed execution receipt",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);vi.mocked(api.v9Skills).mockResolvedValue({receipts:[{id:"receipt",operation:"grid",state:"passed",started_at:"today"}]});vi.mocked(api.v9Insights).mockResolvedValueOnce({items:[]}).mockResolvedValueOnce({success:true}).mockResolvedValueOnce({items:[{id:"f",note:"Review board",operation:"grid",receipt_state:"passed",evidence_available:true,checklist:["Check walls"]}]});
 render(<WorkflowFeedbackPanel/>);fireEvent.click(screen.getByRole("button",{name:"Load execution feedback sources"}));await screen.findByRole("option",{name:"grid / passed / today"});
 fireEvent.change(screen.getByLabelText("Execution receipt"),{target:{value:"receipt"}});fireEvent.change(screen.getByLabelText("What should be improved?"),{target:{value:"Review board"}});fireEvent.change(screen.getByLabelText("Reviewed checklist (one step per line)"),{target:{value:"Check walls"}});fireEvent.click(screen.getByRole("button",{name:"Save reviewed workflow improvement"}));expect(await screen.findByText("Source receipt available")).toBeTruthy();
});
it("does not present a suggestion as verified",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);vi.mocked(api.v9Insights).mockResolvedValue({evidence:{kind:"model_suggestion",value:"Example",verification:"unverified",source:"user label"}});
 render(<EvidenceTypePanel/>);fireEvent.change(screen.getByLabelText("Evidence category"),{target:{value:"model_suggestion"}});fireEvent.change(screen.getByLabelText("Unverified claim"),{target:{value:"Example"}});fireEvent.click(screen.getByRole("button",{name:"Inspect selected evidence"}));expect(await screen.findByText("Verification: unverified")).toBeTruthy();
});
it("generates ideas with selected preferences and no purchases",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);vi.mocked(api.v9Insights).mockResolvedValue({ideas:[{title:"Grid puzzle collection",method:"Fictional puzzles",interest_match:true}]});
 render(<ProjectIdeaPanel/>);fireEvent.click(screen.getByRole("button",{name:"Generate six local project ideas"}));expect(await screen.findByText("Grid puzzle collection")).toBeTruthy();expect(api.v9Insights).toHaveBeenCalledWith("/ideas","POST",{interests:["coding"],skills:[],budget:0,components:[],confirmed:true});
});
