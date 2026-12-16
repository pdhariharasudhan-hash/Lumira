import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { DocumentLibraryPanel } from "../components/Common/DocumentLibraryPanel";
vi.mock("../api/client", () => ({api: {listDocuments: vi.fn(), uploadDocument: vi.fn(), renameDocument: vi.fn()}}));
describe("DocumentLibraryPanel", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());
  it("imports, opens and renames a document", async () => {
    const item = {item_id: "d1", title: "brief.txt", content: "Example text"};
    vi.mocked(api.uploadDocument).mockResolvedValue({success: true});
    vi.mocked(api.listDocuments).mockResolvedValueOnce({success: true, items: [item]}).mockResolvedValueOnce({success: true, items: [{...item, title: "New name"}]});
    vi.mocked(api.renameDocument).mockResolvedValue({success: true});
    render(<DocumentLibraryPanel />);
    const file = new File(["Example text"], "brief.txt", {type: "text/plain"});
    fireEvent.change(screen.getByLabelText("Document to import"), {target: {files: [file]}});
    fireEvent.click(screen.getByRole("button", {name: "Import document"}));
    fireEvent.click(await screen.findByRole("button", {name: "brief.txt"}));
    expect(screen.getByText("Example text")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("New document title"), {target: {value: "New name"}});
    fireEvent.click(screen.getByRole("button", {name: "Rename document"}));
    expect(await screen.findByRole("heading", {name: "New name"})).toBeTruthy();
    expect(api.renameDocument).toHaveBeenCalledWith("d1", "New name");
  });
  it("shows a failed catalog lookup", async () => {
    vi.mocked(api.listDocuments).mockRejectedValue(new Error("Library unavailable"));
    render(<DocumentLibraryPanel />);
    fireEvent.click(screen.getByRole("button", {name: "Load or search documents"}));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
  });
});
