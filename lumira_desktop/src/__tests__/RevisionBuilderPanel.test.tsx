import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {RevisionBuilderPanel} from "../components/Common/RevisionBuilderPanel";
vi.mock("../api/client",()=>({api:{buildRevisionApp:vi.fn(),artifactContentUrl:(id:string)=>"/artifacts/"+id+"/content"}}));
afterEach(()=>{cleanup();vi.restoreAllMocks();});
it("publishes only verified output and reports the actual layout iterations",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.buildRevisionApp).mockResolvedValue({success:true,artifact:{artifact_id:"deck"},iterations:[{layout:"compact",passed:false},{layout:"subject_groups",passed:true}]});
 render(<RevisionBuilderPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Develop revision app"}));
 expect(await screen.findByText("Verified local revision app generated.")).toBeTruthy();
 expect(screen.getByText("compact: requirements not met")).toBeTruthy();
 expect(screen.getByRole("link",{name:"Save revision app ZIP"}).getAttribute("href")).toBe("/artifacts/deck/content");
 expect(screen.getByTitle("Isolated revision app").getAttribute("sandbox")).toBe("");
});
it("does not publish rejected output",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 vi.mocked(api.buildRevisionApp).mockResolvedValue({success:false,iterations:[]});
 render(<RevisionBuilderPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Develop revision app"}));
 expect(await screen.findByText("Validation failed; nothing published.")).toBeTruthy();
 expect(screen.queryByRole("link")).toBeNull();
});
