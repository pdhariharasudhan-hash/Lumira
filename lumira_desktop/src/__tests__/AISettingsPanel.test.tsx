import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { AISettingsPanel } from "../components/Common/AISettingsPanel";

vi.mock("../api/client", () => ({
	api: {
		aiSettingsStatus: vi.fn(),
		aiSettingsSelect: vi.fn(),
		aiSettingsClear: vi.fn(),
		aiSettingsTest: vi.fn(),
	},
}));

const STATUS = {
	success: true,
	ollama: { reachable: true, endpoint: "http://127.0.0.1:11434" },
	installed_models: ["moondream:latest", "qwen2.5-coder:3b", "qwen2.5:1.5b"],
	roles: {
		chat: { saved_model: null, effective_model: "qwen2.5:1.5b", installed: true, recommended_default: "qwen2.5:1.5b" },
		coding: { saved_model: null, effective_model: "qwen2.5-coder:3b", installed: true, recommended_default: "qwen2.5-coder:3b" },
		vision: { saved_model: null, effective_model: "moondream:latest", installed: true, recommended_default: "moondream:latest" },
	},
	ram: { total_mb: 8266, available_mb: 1655, percent_used: 80, source: "windows_api" },
};

describe("AISettingsPanel", () => {
	beforeEach(() => vi.resetAllMocks());
	afterEach(() => cleanup());

	it("renders live Ollama, RAM and installed model status", async () => {
		vi.mocked(api.aiSettingsStatus).mockResolvedValue(STATUS);
		render(<AISettingsPanel />);
		expect(await screen.findByText(/Ollama: reachable/)).toBeTruthy();
		expect(screen.getByText(/1655 MB free of 8266 MB/)).toBeTruthy();
		expect(screen.getByText("3 models installed")).toBeTruthy();
		expect(screen.getByText(/Installed: moondream:latest, qwen2.5-coder:3b, qwen2.5:1.5b/)).toBeTruthy();
		for (const label of ["Chat model model", "Coding model model", "Vision model model"]) {
			const select = screen.getByLabelText(label) as HTMLSelectElement;
			expect(Array.from(select.options).map((o) => o.value)).toEqual(
				expect.arrayContaining(["", "qwen2.5:1.5b", "qwen2.5-coder:3b", "moondream:latest"]),
			);
		}
	});

	it("shows unreachable/empty state when the backend returns an empty payload", async () => {
		vi.mocked(api.aiSettingsStatus).mockResolvedValue({});
		render(<AISettingsPanel />);
		expect(await screen.findByText(/Ollama: unreachable/)).toBeTruthy();
		expect(screen.getByText("RAM: unavailable")).toBeTruthy();
		expect(screen.getByText("0 models installed")).toBeTruthy();
	});

	it("refresh updates the displayed status", async () => {
		vi.mocked(api.aiSettingsStatus)
			.mockResolvedValueOnce({})
			.mockResolvedValueOnce(STATUS);
		render(<AISettingsPanel />);
		expect(await screen.findByText("0 models installed")).toBeTruthy();
		fireEvent.click(screen.getByRole("button", { name: "Refresh status" }));
		expect(await screen.findByText("3 models installed")).toBeTruthy();
		expect(screen.getByText(/Ollama: reachable/)).toBeTruthy();
		expect(api.aiSettingsStatus).toHaveBeenCalledTimes(2);
	});

	it("saves a role selection with confirmation and refreshes", async () => {
		vi.mocked(api.aiSettingsStatus).mockResolvedValue(STATUS);
		vi.mocked(api.aiSettingsSelect).mockResolvedValue({ success: true });
		vi.spyOn(window, "confirm").mockReturnValue(true);
		render(<AISettingsPanel />);
		await screen.findByText("3 models installed");
		fireEvent.change(screen.getByLabelText("Chat model model"), { target: { value: "qwen2.5-coder:3b" } });
		fireEvent.click(screen.getAllByRole("button", { name: "Save" })[0]);
		await waitFor(() => expect(api.aiSettingsSelect).toHaveBeenCalledWith("chat", "qwen2.5-coder:3b"));
		expect((await screen.findByRole("status")).textContent).toContain("chat model saved");
	});

	it("clears a saved selection and runs a connection test", async () => {
		const saved = {
			...STATUS,
			roles: { ...STATUS.roles, chat: { ...STATUS.roles.chat, saved_model: "qwen2.5:1.5b" } },
		};
		vi.mocked(api.aiSettingsStatus).mockResolvedValue(saved);
		vi.mocked(api.aiSettingsClear).mockResolvedValue({ success: true });
		vi.mocked(api.aiSettingsTest).mockResolvedValue({ success: true, model: "qwen2.5:1.5b", inference_tested: true, inference_ok: true });
		vi.spyOn(window, "confirm").mockReturnValue(true);
		render(<AISettingsPanel />);
		await screen.findByText("3 models installed");
		fireEvent.click(screen.getAllByRole("button", { name: "Reset" })[0]);
		await waitFor(() => expect(api.aiSettingsClear).toHaveBeenCalledWith("chat"));
		fireEvent.click(screen.getAllByRole("button", { name: "Test connection" })[0]);
		expect(await screen.findByText(/OK — qwen2\.5:1\.5b listed, inference verified/)).toBeTruthy();
	});
});
