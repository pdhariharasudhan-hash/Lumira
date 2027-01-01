import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9GeometryPanel} from "../components/Common/V9GeometryPanel";
vi.mock("../api/client",()=>({api:{v9Creation:vi.fn(),artifactContentUrl:(id:string)=>"/artifacts/"+id+"/content"}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
const model={success:true,dimensions:[6,4,5],vertices:[[0,0,0],[6,0,0],[6,4,0],[0,4,0]],faces:[[1,2,3,4]],volume:120,edges:4};
it("previews a solid and allows rotation without exporting",async()=>{
 vi.mocked(api.v9Creation).mockResolvedValue(model);
 render(<V9GeometryPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Preview solid"}));
 const preview=await screen.findByRole("img",{name:"Rotatable educational solid preview"});
 const initial=preview.querySelector("polygon")?.getAttribute("points");
 fireEvent.change(screen.getByLabelText("Rotate view"),{target:{value:"90"}});
 expect(preview.querySelector("polygon")?.getAttribute("points")).not.toBe(initial);
 expect(api.v9Creation).toHaveBeenCalledWith("/mesh","POST",{shape:"cuboid",width:6,depth:4,height:5});
});
it("exports only after confirmation and shows evidence mismatch",async()=>{
 vi.spyOn(window,"confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
 vi.mocked(api.v9Creation).mockResolvedValueOnce({...model,artifact:{artifact_id:"model1"}}).mockResolvedValueOnce({success:true,integrity:"mismatch",source:"fixture",actual_sha256:"example"});
 render(<V9GeometryPanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Export solid OBJ"}));
 expect(api.v9Creation).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Export solid OBJ"}));
 expect((await screen.findByRole("link",{name:"Save OBJ"})).getAttribute("href")).toBe("/artifacts/model1/content");
 fireEvent.click(screen.getByRole("button",{name:"Select exported artifact for evidence check"}));
 fireEvent.click(screen.getByRole("button",{name:"Check artifact evidence"}));
 expect(await screen.findByText("Integrity: mismatch")).toBeTruthy();
});
