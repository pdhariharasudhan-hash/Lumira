import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,beforeEach,describe,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {ProjectExportPanel} from "../components/Common/ProjectExportPanel";
vi.mock("../api/client",()=>({api:{projectTextExport:vi.fn(),artifactContentUrl:vi.fn((id:string)=>"/artifacts/"+id+"/content")}}));
describe("ProjectExportPanel",()=>{
  beforeEach(()=>vi.clearAllMocks());
  afterEach(()=>cleanup());
  it("only exports the selected project version after explicit request",async()=>{
    vi.mocked(api.projectTextExport).mockResolvedValue({success:true,project:"study",version:"v1",source_modified:false,file_count:1,files:["README.md"],artifact:{artifact_id:"z1"}});
    render(<ProjectExportPanel project="study" version="v1"/>);
    expect(api.projectTextExport).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Create project text ZIP"}));
    expect(await screen.findByRole("link",{name:"Download project text ZIP"})).toBeTruthy();
    expect(api.projectTextExport).toHaveBeenCalledWith("study","v1");
  });
  it("refuses unconfirmed exports",async()=>{
    vi.mocked(api.projectTextExport).mockResolvedValue({success:false});
    render(<ProjectExportPanel project="study" version="v1"/>);
    fireEvent.click(screen.getByRole("button",{name:"Create project text ZIP"}));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByRole("link",{name:"Download project text ZIP"})).toBeNull();
  });
});
