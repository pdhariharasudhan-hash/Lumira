import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,beforeEach,describe,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {LocalMediaPanel} from "../components/Common/LocalMediaPanel";
vi.mock("../api/client",()=>({api:{playVoiceText:vi.fn(),localSound:vi.fn(),localMusic:vi.fn(),localModel:vi.fn(),artifactContentUrl:vi.fn((id:string)=>"/artifacts/"+id+"/content")}}));
describe("LocalMediaPanel",()=>{
  beforeEach(()=>vi.clearAllMocks());
  afterEach(()=>cleanup());
  it("creates sound and exposes audio controls without autoplay",async()=>{
    vi.mocked(api.localSound).mockResolvedValue({success:true,format:"wav",artifact:{artifact_id:"s1"}});
    render(<LocalMediaPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Generate local media"}));
    expect((await screen.findByRole("status")).textContent).toContain("Saved WAV artifact.");
    expect(api.localSound).toHaveBeenCalledWith("soft_chime",2);
    const audio=screen.getByLabelText("Generated audio preview") as HTMLAudioElement;
    expect(audio.controls).toBe(true);
    expect(audio.autoplay).toBe(false);
  });
  it("generates speech from explicit text and exposes a playable artifact",async()=>{
    vi.mocked(api.playVoiceText).mockResolvedValue({success:true,language:"en",artifact:{artifact_id:"voice1",extension:"wav"}});
    render(<LocalMediaPanel/>);
    fireEvent.change(screen.getByLabelText("Local media type"),{target:{value:"speech"}});
    fireEvent.change(screen.getByLabelText("Speech text"),{target:{value:"Welcome to the study planner."}});
    fireEvent.click(screen.getByRole("button",{name:"Generate local media"}));
    expect((await screen.findByRole("status")).textContent).toContain("Saved WAV artifact.");
    expect(api.playVoiceText).toHaveBeenCalledWith("Welcome to the study planner.","en");
    expect((screen.getByLabelText("Generated audio preview") as HTMLAudioElement).autoplay).toBe(false);
  });
  it("requests an original melody with bounded parameters",async()=>{
    vi.mocked(api.localMusic).mockResolvedValue({success:true,format:"wav",artifact:{artifact_id:"m1"}});
    render(<LocalMediaPanel/>);
    fireEvent.change(screen.getByLabelText("Local media type"),{target:{value:"music"}});
    fireEvent.change(screen.getByLabelText("Tempo (BPM)"),{target:{value:"120"}});
    fireEvent.click(screen.getByRole("button",{name:"Generate local media"}));
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(api.localMusic).toHaveBeenCalledWith("bright",120,1);
  });
  it("renders a wireframe from actual returned coordinates and exposes OBJ",async()=>{
    vi.mocked(api.localModel).mockResolvedValue({success:true,format:"obj",artifact:{artifact_id:"obj1"},vertices:[[0,0,0],[1,0,0],[0,1,0]],faces:[[1,2,3]]});
    render(<LocalMediaPanel/>);
    fireEvent.change(screen.getByLabelText("Local media type"),{target:{value:"model"}});
    fireEvent.click(screen.getByRole("button",{name:"Generate local media"}));
    expect(await screen.findByRole("img",{name:"Wireframe preview of generated educational solid"})).toBeTruthy();
    expect(screen.getByRole("link",{name:"Download generated media"}).getAttribute("download")).toBe("lumira-media.obj");
    expect(api.localModel).toHaveBeenCalledWith("cube",1);
  });
  it("shows provider or storage failure without an output link",async()=>{
    vi.mocked(api.localSound).mockRejectedValue(new Error("Storage unavailable"));
    render(<LocalMediaPanel/>);
    fireEvent.click(screen.getByRole("button",{name:"Generate local media"}));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByRole("link",{name:"Download generated media"})).toBeNull();
  });
});
