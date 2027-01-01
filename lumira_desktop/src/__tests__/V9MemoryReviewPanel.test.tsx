import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9MemoryReviewPanel} from "../components/Common/V9MemoryReviewPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("revokes only after reviewing and explicitly confirming",async()=>{
 vi.mocked(api.v9Tools).mockResolvedValueOnce({count:1,items:[{id:"a",title:"Saved record"}],preview_token:"token"}).mockResolvedValueOnce({changed:1});
 vi.spyOn(window,"confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
 render(<V9MemoryReviewPanel/>);fireEvent.click(screen.getByRole("button",{name:"Review enabled recall records"}));await screen.findByText("Saved record");
 fireEvent.click(screen.getByRole("button",{name:"Disable reviewed recall records"}));expect(api.v9Tools).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole("button",{name:"Disable reviewed recall records"}));expect(await screen.findByText("Recall disabled for 1 records.")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/recall-revoke","POST",{preview_token:"token",confirmed:true});
});
