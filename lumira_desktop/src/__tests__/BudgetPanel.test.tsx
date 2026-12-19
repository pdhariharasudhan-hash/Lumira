import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {api} from "../api/client";
import {BudgetPanel} from "../components/Common/BudgetPanel";
vi.mock("../api/client", () => ({api: {monthlyBudget: vi.fn(), addBudgetEntry: vi.fn(), voidBudgetEntry: vi.fn()}}));
describe("BudgetPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("saves exact paise and displays recorded totals", async () => {
    const entry = {entry_id:"b1",kind:"expense",amount_minor:1005,category:"education",day:"2026-12-16",status:"active"};
    vi.mocked(api.addBudgetEntry).mockResolvedValue({success:true,entry});
    vi.mocked(api.monthlyBudget).mockResolvedValue({success:true,budget:{currency:"INR",month:"2026-12",income_minor:2000,expense_minor:1005,balance_minor:995,entry_count:1,entries:[entry]}});
    render(<BudgetPanel />);
    fireEvent.change(screen.getByLabelText("Amount in rupees"), {target:{value:"10.05"}});
    fireEvent.change(screen.getByLabelText("Entry date"), {target:{value:"2026-12-16"}});
    fireEvent.change(screen.getByLabelText("Budget category"), {target:{value:"education"}});
    fireEvent.click(screen.getByRole("button",{name:"Save budget entry"}));
    expect(await screen.findByText("Budget entry saved.")).toBeTruthy();
    expect(api.addBudgetEntry).toHaveBeenCalledWith({kind:"expense",amount_minor:1005,category:"education",day:"2026-12-16",note:""});
    expect(await screen.findByText(/Recorded balance:.*9.95/)).toBeTruthy();
  });
  it("rejects fractional paise without saving", async () => {
    render(<BudgetPanel />);
    fireEvent.change(screen.getByLabelText("Amount in rupees"), {target:{value:"1.005"}});
    fireEvent.click(screen.getByRole("button",{name:"Save budget entry"}));
    expect((await screen.findByRole("alert")).textContent).toContain("two decimals");
    expect(api.addBudgetEntry).not.toHaveBeenCalled();
  });
});
