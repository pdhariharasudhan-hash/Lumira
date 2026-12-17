import {cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "../api/client";
import {V9HealthPanel} from "../components/Common/V9HealthPanel";
vi.mock("../api/client",()=>({api:{v9Assurance:vi.fn()}}));
afterEach(()=>{cleanup();vi.resetAllMocks();});
it("reports invalid stores and does not claim provider connectivity",async()=>{
 vi.mocked(api.v9Assurance).mockResolvedValue({status:"attention",stores:[{store:"study_review.json",status:"invalid"}],providers:[{name:"research",status:"registered_not_probed"}],resources:{cpu:{system_percent:22,source:"fixture"},memory:{available_gib:2},api_spending:{status:"unavailable"}}});
 render(<V9HealthPanel/>);fireEvent.click(screen.getByRole("button",{name:"Run local diagnostics"}));
 expect(await screen.findByText("Local status: attention")).toBeTruthy();
 expect(screen.getByText("study_review.json: invalid")).toBeTruthy();
 expect(screen.getByText("research: registered_not_probed")).toBeTruthy();
 expect(screen.getByText(/API spending: unavailable/)).toBeTruthy();
});
it("measures resources independently without inventing unavailable CPU",async()=>{
 vi.mocked(api.v9Assurance).mockResolvedValue({cpu:{system_percent:null,source:"unavailable"},memory:{available_gib:1},api_spending:{status:"unavailable"}});
 render(<V9HealthPanel/>);fireEvent.click(screen.getByRole("button",{name:"Measure resources"}));
 expect(await screen.findByText("System CPU: Unavailable (unavailable)")).toBeTruthy();
});
