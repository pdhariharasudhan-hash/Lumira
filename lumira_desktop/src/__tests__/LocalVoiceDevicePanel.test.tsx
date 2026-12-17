import {cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {LocalVoiceDevicePanel} from "../components/Common/LocalVoiceDevicePanel";
vi.mock("../api/client",()=>({api:{localVoiceDevice:vi.fn(),localSpeechRecording:vi.fn(),localShapeRecognition:vi.fn()}}));
beforeEach(()=>{vi.resetAllMocks();vi.spyOn(window,"confirm").mockReturnValue(true);});
afterEach(cleanup);
it("recognizes an explicitly chosen file, without dispatching its text",async()=>{
 vi.mocked(api.localSpeechRecording).mockResolvedValue({success:true,text:"Hello Lumira",speech_present:true,wake_detected:true});
 render(<LocalVoiceDevicePanel/>);
 const file=new File(["fixture"],"speech.wav",{type:"audio/wav"});
 fireEvent.change(screen.getByLabelText("Local speech recording"),{target:{files:[file]}});
 vi.mocked(window.confirm).mockReturnValueOnce(false);
 fireEvent.click(screen.getByRole("button",{name:"Recognize selected speech"}));
 expect(api.localSpeechRecording).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole("button",{name:"Recognize selected speech"}));
 expect(await screen.findByText("Lumira greeting detected; no command executed.")).toBeTruthy();
 expect(api.localSpeechRecording).toHaveBeenCalledWith("/recognize",file,"en");
});
it("adds selected turns and explicitly discards session",async()=>{
 const session={id:"voice1",language:"en",turns:[]};
 vi.mocked(api.localVoiceDevice).mockResolvedValueOnce({success:true,session}).mockResolvedValueOnce({success:true,stopped:true});
 vi.mocked(api.localSpeechRecording).mockResolvedValue({success:true,session:{...session,turns:[{number:1,text:"Study notes",reply:"Review the text"}]}});
 render(<LocalVoiceDevicePanel/>);
 fireEvent.click(screen.getByRole("button",{name:"Start local voice session"}));
 await screen.findByRole("button",{name:"Add selected voice turn"});
 fireEvent.change(screen.getByLabelText("Local speech recording"),{target:{files:[new File(["wav"],"study.wav")]}});
 fireEvent.click(screen.getByRole("button",{name:"Add selected voice turn"}));
 expect(await screen.findByText("Turn 1: Study notes")).toBeTruthy();
 fireEvent.click(screen.getByRole("button",{name:"Stop and discard session"}));
 await waitFor(()=>expect(screen.queryByText("Turn 1: Study notes")).toBeNull());
});
it("runs only the confirmed local software indicator rule",async()=>{
 vi.mocked(api.localVoiceDevice).mockResolvedValue({success:true,telemetry:{memory_used_percent:70},indicator:"attention",transport:"authenticated_loopback_http",physical_actuation:false});
 render(<LocalVoiceDevicePanel/>);
 fireEvent.change(screen.getByLabelText("Memory alert threshold (%)"),{target:{value:"60"}});
 fireEvent.click(screen.getByRole("button",{name:"Evaluate software indicator"}));
 expect(await screen.findByText("Indicator: attention")).toBeTruthy();
 expect(api.localVoiceDevice).toHaveBeenCalledWith("/device/rule","POST",{confirmed:true,threshold:60});
});

it("recognizes selected educational shapes without camera access",async()=>{
 vi.mocked(api.localShapeRecognition).mockResolvedValue({success:true,objects:[{kind:"circle",box:{x:12,y:20,width:40,height:40}}]});
 render(<LocalVoiceDevicePanel/>);
 const file=new File(["fixture"],"shapes.png",{type:"image/png"});
 fireEvent.change(screen.getByLabelText("Educational shape image"),{target:{files:[file]}});
 fireEvent.click(screen.getByRole("button",{name:"Recognize educational shapes"}));
 expect(await screen.findByText("circle: x=12, y=20, 40 x 40")).toBeTruthy();
 expect(api.localShapeRecognition).toHaveBeenCalledWith(file);
});
