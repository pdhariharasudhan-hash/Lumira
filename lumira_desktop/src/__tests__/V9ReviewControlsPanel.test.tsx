import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9PrivacyControlsPanel,V9ReviewTeamPanel} from "../components/Common/V9ReviewControlsPanel";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("reviews then restricts provider access with confirmation",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({mode:{mode:"offline"},review_token:"fixture",autonomy:{},external_access_revoked:true});
 render(<V9PrivacyControlsPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Review privacy controls"}));
 fireEvent.click(await screen.findByRole("button",{name:"Disable cloud access"}));
 expect(await screen.findByText(/Cloud consent revoked/)).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/privacy-controls/restrict","POST",{review_token:"fixture",confirmed:true});
});
it("runs only selected reviewers",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.v9Tools).mockResolvedValue({all_passed:true,reports:[]});
 render(<V9ReviewTeamPanel/>);
 fireEvent.click(screen.getByLabelText("engineering reviewer"));
 fireEvent.click(screen.getByRole("button",{name:"Run selected reviewers"}));
 expect(await screen.findByText("Selected checks passed")).toBeTruthy();
 expect(api.v9Tools).toHaveBeenCalledWith("/review-team","POST",{roles:["engineering"],confirmed:true});
});
