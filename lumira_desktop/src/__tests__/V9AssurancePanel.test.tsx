import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9AssurancePanel} from "../components/Common/V9AssurancePanel";
vi.mock("../api/client",()=>({api:{v9Assurance:vi.fn(),v9BackupRehearsal:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("shows recorded deadlines rather than predicted productivity",async()=>{
 vi.mocked(api.v9Assurance).mockResolvedValue({success:true,start:"2026-12-17",end_exclusive:"2026-12-24",due_count:1,overdue_count:0,due_next_seven_days:[{id:"task",title:"Review",due_at:"2026-12-19"}],suggestions:["Choose a manageable priority."]});
 render(<V9AssurancePanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Review next seven days"}));
 expect(await screen.findByText("1 due, 0 overdue")).toBeTruthy();
 expect(screen.getByText("Review - 2026-12-19")).toBeTruthy();
});
it("shows failed checks and does not report success",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Assurance).mockResolvedValue({success:false,checks:[{name:"grid_path",status:"failed"}]});
 render(<V9AssurancePanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Run local self-checks"}));
 expect(await screen.findByText("One or more fixed checks failed.")).toBeTruthy();
 expect(screen.getByText("grid_path: failed")).toBeTruthy();
});
it("rehearses only the selected backup after confirmation",async()=>{
 vi.spyOn(window,"confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
 vi.mocked(api.v9BackupRehearsal).mockResolvedValue({success:true,file_count:2,live_data_modified:false});
 render(<V9AssurancePanel/>);
 const file=new File(["fixture"],"backup.zip",{type:"application/zip"});
 fireEvent.change(screen.getByLabelText("Backup ZIP for rehearsal"),{target:{files:[file]}});
 fireEvent.click(screen.getByRole("button",{name:"Rehearse backup recovery"}));
 expect(api.v9BackupRehearsal).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Rehearse backup recovery"}));
 expect(await screen.findByText("Live data modified: No")).toBeTruthy();
 expect(api.v9BackupRehearsal).toHaveBeenCalledWith(file);
});
