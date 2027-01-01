import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9PortfolioPanel,V9ResearchComparePanel} from "../components/Common/V9PortfolioPanel";
vi.mock("../api/client",()=>({api:{v9Portfolio:vi.fn(),v9Skills:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("saves an explicitly reviewed milestone and refreshes the selected project",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Portfolio).mockResolvedValueOnce({success:true,item:{id:"m"}}).mockResolvedValueOnce({reviewed_progress:0,milestones:[{id:"m",phase:"Review",title:"Angles",status:"planned",acceptance:"Check examples",note:"Start",receipt_state:"not_linked"}]});
 render(<V9PortfolioPanel/>);
 for(const [name,value] of [["Portfolio project","Geometry"],["Milestone title","Angles"],["Acceptance criteria","Check examples"],["Review note or blocker","Start"]])fireEvent.change(screen.getByLabelText(name),{target:{value}});
 fireEvent.click(screen.getByRole("button",{name:"Save milestone"}));
 expect(await screen.findByText("Review / Angles")).toBeTruthy();
 expect(api.v9Portfolio).toHaveBeenCalledWith("/milestones","POST",expect.objectContaining({project:"Geometry",confirmed:true,revision:null}));
});
it("compares only selected sources and displays cited excerpts",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Portfolio).mockResolvedValueOnce({items:[{id:"a",title:"Notes A"},{id:"b",title:"Notes B"},{id:"c",title:"Other"}]}).mockResolvedValueOnce({sources:[{id:"a",title:"Notes A",citation:"S1",source:"A",matching_paragraphs:1,excerpts:[{paragraph:2,text:"Angles measured in degrees"}]}]});
 render(<V9ResearchComparePanel/>);fireEvent.click(screen.getByRole("button",{name:"Load local document labels"}));
 fireEvent.click(await screen.findByLabelText("Notes A"));fireEvent.click(screen.getByLabelText("Notes B"));
 fireEvent.change(screen.getByLabelText("Research comparison topic"),{target:{value:"angles"}});
 fireEvent.click(screen.getByRole("button",{name:"Compare selected sources"}));
 expect(await screen.findByText("[S1], paragraph 2")).toBeTruthy();
 expect(api.v9Portfolio).toHaveBeenCalledWith("/research","POST",{query:"angles",identifiers:["a","b"],confirmed:true});
});
