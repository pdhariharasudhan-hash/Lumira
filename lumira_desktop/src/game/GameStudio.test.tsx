import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {GameStudio} from "./GameStudio";
import {compileRoad} from "./roadCompiler";
vi.mock("../api/client",()=>({api:{v9Creation:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();});
const track={world:"forest",time:"day",weather:"rain",car:"mint",traffic:false,difficulty:"normal",distance:900,seed:31};
it("only compiles recognized data",()=>{
  expect(compileRoad(track)).toContain('"world":"forest"');
  expect(()=>compileRoad({...track,car:"</script>"})).toThrow();
  expect(()=>compileRoad({...track,url:"https://example.org"})).toThrow();
});
it("previews a sandboxed design without network permissions or an automatic save",async()=>{
  vi.mocked(api.v9Creation).mockResolvedValue({track,source:"offline rules",options:[]});
  render(<GameStudio/>);
  fireEvent.click(screen.getByText("Build preview"));
  await screen.findByText("Built with offline rules");
  const preview=screen.getByTitle("Playable game");
  expect(preview.getAttribute("sandbox")).toBe("allow-scripts");
  expect(preview.getAttribute("srcdoc")).toContain('"car":"mint"');
  expect(api.v9Creation).toHaveBeenCalledTimes(1);
});
it("retains preview on failure and requires save consent",async()=>{
  vi.mocked(api.v9Creation).mockRejectedValue(new Error("Offline"));
  vi.spyOn(window,"confirm").mockReturnValue(false);
  render(<GameStudio/>);
  const first=screen.getByTitle("Playable game");
  fireEvent.click(screen.getByText("Build preview"));
  await screen.findByText("Offline");
  expect(screen.getByTitle("Playable game")).toBe(first);
  fireEvent.click(screen.getByText("Save revision"));
  expect(api.v9Creation).toHaveBeenCalledTimes(1);
});
