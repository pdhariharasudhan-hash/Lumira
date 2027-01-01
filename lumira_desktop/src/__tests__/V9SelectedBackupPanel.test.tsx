import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9SelectedBackupPanel} from "../components/Common/V9SelectedBackupPanel";
vi.mock("../api/client",()=>({api:{v9Assurance:vi.fn(),v9SelectedBackup:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("does not export without confirmation or include invalid stores",async()=>{
 vi.mocked(api.v9Assurance).mockResolvedValue({items:[{store:"memory.json",status:"healthy"},{store:"broken.json",status:"invalid"}]});
 vi.spyOn(window,"confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
 vi.mocked(api.v9SelectedBackup).mockRejectedValue(new Error("Fixture error"));
 render(<V9SelectedBackupPanel/>);fireEvent.click(screen.getByRole("button",{name:"List recognized backup stores"}));
 expect((await screen.findByLabelText("broken.json / invalid") as HTMLInputElement).disabled).toBe(true);
 fireEvent.click(screen.getByLabelText("memory.json / healthy"));
 fireEvent.click(screen.getByRole("button",{name:"Export rehearsed backup"}));expect(api.v9SelectedBackup).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Export rehearsed backup"}));expect(await screen.findByText("Fixture error")).toBeTruthy();
 expect(api.v9SelectedBackup).toHaveBeenCalledWith(["memory.json"]);
});
