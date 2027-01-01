import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9Workspaces} from "../components/Common/V9Workspaces";
import {swipeDirection} from "../components/Common/workspaceSwipe";
vi.mock("../api/client",()=>({api:{v9Tools:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
it("calibrates local horizontal swipe only",()=>{
 expect(swipeDirection(-100,5,80)).toBe(1);
 expect(swipeDirection(100,5,80)).toBe(-1);
 expect(swipeDirection(70,0,80)).toBe(0);
 expect(swipeDirection(100,70,80)).toBe(0);
 expect(swipeDirection(Infinity,0,80)).toBe(0);
 render(<V9Workspaces sections={[{name:"One",content:<p>First view</p>},{name:"Two",content:<p>Second view</p>}]}/>);
 expect(screen.queryByLabelText("Workspace swipe pad")).toBeNull();
 fireEvent.click(screen.getByLabelText("Enable workspace swipe pad"));
 expect(screen.getByLabelText("Workspace swipe pad")).toBeTruthy();
 fireEvent.click(screen.getByRole("button",{name:"Next workspace"}));
 expect(screen.getByText("Second view")).toBeTruthy();
});
it("applies only reviewed settings to the live workspace",async()=>{
 vi.spyOn(window,"confirm").mockReturnValue(true);
 const settings={width:75,lightweight:true,swipe:false,swipe_threshold:80};
 vi.mocked(api.v9Tools).mockImplementation(async(path)=>path.endsWith("/preview")?{base_revision:1,can_apply:true,preview_token:"fixture",diff:[],checks:{allowed_fields:true}}:path.endsWith("/apply")?{applied:true,current:{settings}}:{history:[{revision:1,kind:"initial"}]});
 render(<V9Workspaces sections={[{name:"Overview",content:<input aria-label="Draft" defaultValue="one"/>}]}/>);
 fireEvent.click(screen.getByText("Reviewed workspace improvements"));
 fireEvent.change(screen.getByLabelText("Draft"),{target:{value:"edited"}});
 fireEvent.click(screen.getByRole("button",{name:"Preview current preferences"}));
 fireEvent.click(await screen.findByRole("button",{name:"Apply reviewed settings"}));
 expect(await screen.findByText("Verified settings saved as a new revision.")).toBeTruthy();
 expect(screen.getByLabelText("Overview workspace").style.width).toBe("75%");
 expect((screen.getByLabelText("Draft") as HTMLInputElement).value).toBe("edited");
});

it("changes only the workspace from a matching horizontal pointer gesture",()=>{
 render(<V9Workspaces sections={[{name:"One",content:<p>First view</p>},{name:"Two",content:<p>Second view</p>}]}/>);
 fireEvent.click(screen.getByLabelText("Enable workspace swipe pad"));
 const pad=screen.getByLabelText("Workspace swipe pad");
 function pointer(type:string,x:number,y:number,id=1){
  const event=new Event(type,{bubbles:true});
  Object.assign(event,{clientX:x,clientY:y,pointerId:id,isPrimary:true,button:0});
  fireEvent(pad,event);
 }
 pointer("pointerdown",160,20);pointer("pointerup",30,120);
 expect(screen.getByRole("button",{name:"One"}).getAttribute("aria-pressed")).toBe("true");
 pointer("pointerdown",160,20);pointer("pointercancel",30,20);pointer("pointerup",30,20);
 expect(screen.getByRole("button",{name:"One"}).getAttribute("aria-pressed")).toBe("true");
 pointer("pointerdown",160,20);pointer("pointerup",30,20,2);
 expect(screen.getByRole("button",{name:"One"}).getAttribute("aria-pressed")).toBe("true");
 pointer("pointerdown",160,20);pointer("pointerup",30,20);
 expect(screen.getByRole("button",{name:"Two"}).getAttribute("aria-pressed")).toBe("true");
 fireEvent.click(screen.getByLabelText("Enable workspace swipe pad"));
 expect(screen.queryByLabelText("Workspace swipe pad")).toBeNull();
});
