import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9ApproachRankPanel} from "../components/Common/V9ApproachRankPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("requires reviewed estimates and shows no feasible option without claiming success",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({recommendation:null,approaches:[]});
 render(<V9ApproachRankPanel/>);
 const button=screen.getByRole("button",{name:"Rank reviewed approaches"}) as HTMLButtonElement;
 expect(button.disabled).toBe(true);
 fireEvent.change(screen.getByLabelText("Comparison objective"),{target:{value:"Review notes"}});
 for(const label of ["Fastest","Most efficient","Lowest cost","Highest quality","Most automated","Best overall"]){
  fireEvent.change(screen.getByLabelText(label+" method"),{target:{value:"Review notes"}});
  for(const [k,v] of [["minutes","20"],["cost","0"],["quality","3"],["reusability","3"],["automation","1"],["complexity","2"]])fireEvent.change(screen.getByLabelText(label+" "+k),{target:{value:v}});
 }
 expect(button.disabled).toBe(false);fireEvent.click(button);
 expect(await screen.findByText("Recommended approach: None within constraints")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledTimes(1);
});

it("runs an explicitly selected fixed check only after a feasible reviewed approach",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValueOnce({recommendation:"balanced",approaches:[{id:"balanced",label:"Best overall",eligible:true,minutes:20,cost:0}]}).mockResolvedValueOnce({execution_scope:"Explicit built-in check only; goal and other milestones remain unverified.",check:{status:"passed",duration_ms:1}});
 render(<V9ApproachRankPanel/>);
 fireEvent.change(screen.getByLabelText("Comparison objective"),{target:{value:"Review notes"}});
 for(const label of ["Fastest","Most efficient","Lowest cost","Highest quality","Most automated","Best overall"]){
  fireEvent.change(screen.getByLabelText(label+" method"),{target:{value:"Review notes"}});
  for(const [k,v] of [["minutes","20"],["cost","0"],["quality","3"],["reusability","3"],["automation","1"],["complexity","2"]])fireEvent.change(screen.getByLabelText(label+" "+k),{target:{value:v}});
 }
 fireEvent.click(screen.getByRole("button",{name:"Rank reviewed approaches"}));
 await screen.findByText("Recommended approach: balanced");
 fireEvent.change(screen.getByLabelText("Selected eligible approach"),{target:{value:"balanced"}});
 fireEvent.change(screen.getByLabelText("Milestone title"),{target:{value:"Check geometry"}});
 fireEvent.change(screen.getByLabelText("Milestone acceptance criteria"),{target:{value:"Fixed check passes"}});
 fireEvent.click(screen.getByRole("button",{name:"Run selected fixed check"}));
 expect(await screen.findByText("Explicit built-in check only; goal and other milestones remain unverified.")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenLastCalledWith("/approach-check","POST",expect.objectContaining({selected:"balanced",check_id:"geometry",confirmed:true}));
});
