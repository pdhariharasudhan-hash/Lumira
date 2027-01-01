import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ImageUnderstandingPanel } from "../components/ImageUnderstanding/ImageUnderstandingPanel";
import { useLocalFilePreview } from "../components/Common/useLocalFilePreview";

vi.mock("../api/client", () => ({
  api: { providerStatus: vi.fn().mockResolvedValue({providers:{}}), analyzeImage: vi.fn(), createBinaryArtifact: vi.fn(), createArtifact: vi.fn() },
}));

const file = new File(["sample"], "example.png", {type:"image/png"});
function Preview({selected}:{selected:File|null}) {
  return <span>{useLocalFilePreview(selected)}</span>;
}

describe("Session-only multimodal previews", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("URL", Object.assign(class extends URL {}, {
      createObjectURL: vi.fn().mockReturnValue("blob:local-preview"),
      revokeObjectURL: vi.fn(),
    }));
  });
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
  it("releases the object URL when the file is removed", () => {
    const {rerender} = render(<Preview selected={file}/>);
    expect(screen.getByText("blob:local-preview")).toBeTruthy();
    rerender(<Preview selected={null}/>);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:local-preview");
  });
  it("keeps the file workflow available if object URLs are unsupported", () => {
    vi.mocked(URL.createObjectURL).mockImplementationOnce(() => { throw new Error("Unsupported Blob"); });
    render(<Preview selected={file}/>);
    expect(screen.queryByText("blob:local-preview")).toBeNull();
  });
  it("pastes a selected image without submitting it", async () => {
    render(<ImageUnderstandingPanel/>);
    await screen.findByText("Not configured");
    fireEvent.paste(screen.getByLabelText("What should Lumira inspect?"), {clipboardData:{files:[file]}});
    expect(screen.getByAltText("Selected image preview")).toBeTruthy();
    expect(api.analyzeImage).not.toHaveBeenCalled();
  });
  it("presents dropped images locally without invoking the vision provider", async () => {
    render(<ImageUnderstandingPanel/>);
    await screen.findByText("Not configured");
    fireEvent.drop(screen.getByLabelText("Image file"), {dataTransfer:{files:[file]}});
    expect(screen.getByAltText("Selected image preview").getAttribute("src")).toBe("blob:local-preview");
    expect(api.analyzeImage).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Remove image"}));
    expect(screen.queryByAltText("Selected image preview")).toBeNull();
  });
  it("preserves the analyzed prompt when the draft prompt changes before saving", async () => {
    vi.mocked(api.analyzeImage).mockResolvedValue({success:true,description:"Result"});
    vi.mocked(api.createBinaryArtifact).mockResolvedValue({success:true,artifact_id:"image-1"});
    vi.mocked(api.createArtifact).mockResolvedValue({success:true,artifact_id:"report-1"});
    render(<ImageUnderstandingPanel/>);
    fireEvent.change(screen.getByLabelText("Image file"),{target:{files:[file]}});
    fireEvent.change(screen.getByLabelText("What should Lumira inspect?"),{target:{value:"First prompt"}});
    fireEvent.click(screen.getByRole("button",{name:"Analyze image"}));
    await screen.findByText("Result");
    fireEvent.change(screen.getByLabelText("What should Lumira inspect?"),{target:{value:"Changed draft"}});
    fireEvent.click(screen.getByRole("button",{name:"Save image + analysis to Artifact Manager"}));
    await waitFor(()=>expect(api.createArtifact).toHaveBeenCalledWith(expect.objectContaining({content:expect.stringContaining("First prompt")})));
    expect(vi.mocked(api.createArtifact).mock.calls[0][0].content).not.toContain("Changed draft");
  });
});
