import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OllamaStatusIndicator } from "../components/Common/OllamaStatusIndicator";

const RUNNING = {
	mode: "auto",
	service: "running",
	ownership: "lumira",
	api: "connected",
	selected_model: "qwen2.5-coder:3b",
	installed_models: ["qwen2.5:1.5b", "qwen2.5-coder:3b"],
	loaded_models: ["qwen2.5:1.5b"],
	ram_available_mb: 4096,
	ram_total_mb: 16384,
	last_error: null,
};

function mockStatus(payload: unknown, ok = true) {
	vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
		const url = String(input);
		if (url === "/local-ollama/status" && (!init || init.method === undefined)) {
			return { ok, json: async () => payload } as Response;
		}
		if (url === "/local-ollama/mode") {
			return { ok: true, json: async () => ({ success: true, mode: JSON.parse(String(init?.body)).mode }) } as Response;
		}
		if (url === "/local-ollama/stop") {
			return { ok: true, json: async () => ({ success: true, result: "stopped" }) } as Response;
		}
		return { ok: false, json: async () => ({}) } as Response;
	}));
}

describe("OllamaStatusIndicator", () => {
	beforeEach(() => vi.restoreAllMocks());
	afterEach(() => {
		cleanup();
		vi.unstubAllGlobals();
	});

	it("shows the green Ready label when Ollama is running and reachable", async () => {
		mockStatus(RUNNING);
		render(<OllamaStatusIndicator />);
		expect(await screen.findByText("Ollama Ready")).toBeTruthy();
		expect(screen.getByLabelText("Ollama status: Ollama Ready")).toBeTruthy();
	});

	it("shows Starting for a starting service and Disabled in off mode", async () => {
		mockStatus({ ...RUNNING, service: "starting", api: "disconnected" });
		const first = render(<OllamaStatusIndicator />);
		expect(await screen.findByText("Ollama Starting")).toBeTruthy();
		first.unmount();
		cleanup();
		mockStatus({ ...RUNNING, mode: "off" });
		render(<OllamaStatusIndicator />);
		expect(await screen.findByText("Ollama Disabled")).toBeTruthy();
	});

	it("shows Offline with the last error when the API is unreachable", async () => {
		mockStatus({ mode: "auto", service: "failed", api: "disconnected", last_error: "Ollama launch failed" });
		render(<OllamaStatusIndicator />);
		expect(await screen.findByText("Ollama Offline")).toBeTruthy();
		fireEvent.click(screen.getByLabelText("Ollama status: Ollama Offline"));
		expect(await screen.findByText("Ollama launch failed")).toBeTruthy();
		expect(screen.getByText("Retry")).toBeTruthy();
	});

	it("opens the control panel with live details and switches control mode", async () => {
		mockStatus(RUNNING);
		render(<OllamaStatusIndicator />);
		fireEvent.click(await screen.findByLabelText("Ollama status: Ollama Ready"));
		expect(await screen.findByText("Control mode")).toBeTruthy();
		expect(screen.getByText("LUMIRA")).toBeTruthy();
		expect(screen.getByText("Connected")).toBeTruthy();
		expect(screen.getByText("qwen2.5-coder:3b")).toBeTruthy();
		expect(screen.getByText("qwen2.5:1.5b")).toBeTruthy();
		expect(screen.getByText(/4096 MB \/ 16384 MB/)).toBeTruthy();
		const manual = screen.getByRole("button", { name: "Manual" });
		fireEvent.click(manual);
		await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalledWith(
			"/local-ollama/mode",
			expect.objectContaining({ method: "POST" }),
		));
	});

	it("stop requires confirmation before posting", async () => {
		const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(false);
		mockStatus(RUNNING);
		render(<OllamaStatusIndicator />);
		fireEvent.click(await screen.findByLabelText("Ollama status: Ollama Ready"));
		fireEvent.click(await screen.findByRole("button", { name: "Stop" }));
		expect(confirmSpy).toHaveBeenCalled();
		expect(vi.mocked(fetch).mock.calls.some(([input]) => String(input) === "/local-ollama/stop")).toBe(false);
	});
});
