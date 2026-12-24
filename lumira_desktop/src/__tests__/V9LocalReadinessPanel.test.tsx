import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9ModelReadinessPanel,V9CallReminderPanel} from "../components/Common/V9LocalReadinessPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("explicitly checks model listing and distinguishes inference",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({status:"model_listed"});
 render(<V9ModelReadinessPanel/>);
 fireEvent.change(screen.getByLabelText("Expected model"),{target:{value:"demo"}});
 fireEvent.click(screen.getByRole("button",{name:"Probe model listing"}));
 expect(await screen.findByText("model_listed | Inference not verified.")).toBeTruthy();
});
it("saves a confirmed local calendar reminder only",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({conflict_ids:[]});
 render(<V9CallReminderPanel/>);
 fireEvent.change(screen.getByLabelText("Call label"),{target:{value:"Study"}});
 fireEvent.change(screen.getByLabelText("Call date and time"),{target:{value:"2027-01-01T12:00"}});
 fireEvent.click(screen.getByRole("button",{name:"Save local call reminder"}));
 expect(await screen.findByText(/Saved local calendar event/)).toBeTruthy();
});

it("schedules a separate confirmed inbox alert",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({reminder:{id:"fixture"}});
 render(<V9CallReminderPanel/>);
 fireEvent.change(screen.getByLabelText("Call label"),{target:{value:"Study"}});
 fireEvent.change(screen.getByLabelText("Call date and time"),{target:{value:"2027-01-01T12:00"}});
 fireEvent.click(screen.getByRole("button",{name:"Save local inbox alert"}));
 expect(await screen.findByText(/Saved local inbox reminder/)).toBeTruthy();
 expect(api.v9Tools).toHaveBeenLastCalledWith("/call-alert","POST",expect.objectContaining({confirmed:true,label:"Study"}));
});
