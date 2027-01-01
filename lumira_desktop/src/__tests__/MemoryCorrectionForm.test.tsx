import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { MemoryCorrectionForm } from "../components/Common/MemoryCorrectionForm";

vi.mock("../api/client", () => ({ api: { evolveMemory: vi.fn() } }));

describe("MemoryCorrectionForm", () => {
  beforeEach(() => vi.clearAllMocks());
  afterEach(() => cleanup());

  function fill() {
    fireEvent.change(screen.getByLabelText("Memory record ID to correct"), { target: { value: "experience-1" } });
    fireEvent.change(screen.getByLabelText("Field to correct"), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("Corrected value"), { target: { value: "Corrected outcome" } });
    fireEvent.change(screen.getByLabelText("Correction reason"), { target: { value: "User correction" } });
  }

  it("submits a bounded correction and refreshes only after confirmation", async () => {
    vi.mocked(api.evolveMemory).mockResolvedValue({ status: "ok", data: { verified: false } });
    const onSaved = vi.fn();
    render(<MemoryCorrectionForm onSaved={onSaved} />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1));
    expect(api.evolveMemory).toHaveBeenCalledWith({
      collection: "experiences", record_id: "experience-1", correction: { outcome: "Corrected outcome" }, reason: "User correction",
    });
    expect(screen.getByRole("status").textContent).toContain("Correction saved");
  });

  it("preserves the draft and never reports success when the server rejects it", async () => {
    vi.mocked(api.evolveMemory).mockRejectedValue(new Error("Record not found"));
    const onSaved = vi.fn();
    render(<MemoryCorrectionForm onSaved={onSaved} />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Record not found");
    expect((screen.getByLabelText("Corrected value") as HTMLTextAreaElement).value).toBe("Corrected outcome");
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("never offers identity or verification fields", () => {
    render(<MemoryCorrectionForm onSaved={vi.fn()} />);
    const select = screen.getByLabelText("Field to correct") as HTMLSelectElement;
    expect(Array.from(select.options).map((option) => option.textContent)).toEqual(["Summary", "Outcome"]);
    expect((screen.getByRole("button", { name: "Save correction" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
