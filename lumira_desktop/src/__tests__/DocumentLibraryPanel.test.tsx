import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { DocumentLibraryPanel } from "../components/Common/DocumentLibraryPanel";
vi.mock("../api/client", () => ({api: {listDocuments: vi.fn(), uploadDocument: vi.fn(), generateOfficeDocument: vi.fn(), renameDocument: vi.fn()}}));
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


describe("DocumentLibraryPanel office document generation", () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(() => cleanup());

  it("creates a Word document and exposes the stored artifact download", async () => {
    vi.mocked(api.generateOfficeDocument).mockResolvedValue({
      success: true,
      document: {filename: "annual_report.docx", download_url: "/artifacts/a1/content"},
    });
    render(<DocumentLibraryPanel />);
    fireEvent.change(screen.getByLabelText("Document title"), {target: {value: "Annual report"}});
    fireEvent.change(screen.getByLabelText("Paragraphs (separate paragraphs with a blank line)"), {
      target: {value: "First paragraph.\n\nSecond paragraph."},
    });
    fireEvent.click(screen.getByRole("button", {name: "Create office document"}));
    const download = await screen.findByRole("link", {name: "Download annual_report.docx"});
    expect(download.getAttribute("href")).toBe("/artifacts/a1/content");
    expect(api.generateOfficeDocument).toHaveBeenCalledWith({
      format: "docx",
      title: "Annual report",
      paragraphs: ["First paragraph.", "Second paragraph."],
    });
  });

  it("converts tab-separated spreadsheet formulas into explicit formula cells", async () => {
    vi.mocked(api.generateOfficeDocument).mockResolvedValue({
      success: true,
      document: {filename: "budget.xlsx", download_url: "/artifacts/a2/content"},
    });
    render(<DocumentLibraryPanel />);
    fireEvent.change(screen.getByLabelText("Format"), {target: {value: "xlsx"}});
    fireEvent.change(screen.getByLabelText("Document title"), {target: {value: "Budget"}});
    fireEvent.change(screen.getByLabelText("Spreadsheet rows (tab-separated cells; supported formulas start with =)"), {
      target: {value: "Item\tAmount\nHardware\t1200\nTotal\t=SUM(B2:B2)"},
    });
    fireEvent.click(screen.getByRole("button", {name: "Create office document"}));
    await screen.findByRole("link", {name: "Download budget.xlsx"});
    expect(api.generateOfficeDocument).toHaveBeenCalledWith({
      format: "xlsx",
      title: "Budget",
      sheets: [{name: "Sheet1", rows: [["Item", "Amount"], ["Hardware", "1200"], ["Total", {formula: "=SUM(B2:B2)"}]]}],
    });
  });

  it("reports generation failures without showing a download link", async () => {
    vi.mocked(api.generateOfficeDocument).mockRejectedValue(new Error("Office generator unavailable"));
    render(<DocumentLibraryPanel />);
    fireEvent.change(screen.getByLabelText("Document title"), {target: {value: "Unavailable"}});
    fireEvent.change(screen.getByLabelText("Paragraphs (separate paragraphs with a blank line)"), {target: {value: "Text"}});
    fireEvent.click(screen.getByRole("button", {name: "Create office document"}));
    expect((await screen.findByRole("alert")).textContent).toContain("unavailable");
    expect(screen.queryByRole("link", {name: /Download/})).toBeNull();
  });

});
