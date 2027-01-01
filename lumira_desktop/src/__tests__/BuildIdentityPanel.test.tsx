import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BuildIdentityPanel } from "../components/Common/BuildIdentityPanel";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("BuildIdentityPanel", () => {
	it("shows version, commit, build time and install path", async () => {
		vi.stubGlobal("fetch", vi.fn(async () => ({
			ok: true,
			json: async () => ({
				version: "1.0.0", commit: "d3eb157d4589e3ed18b7b5833ce112d498c351ac",
				commitShort: "d3eb157", builtAt: "2026-12-31T00:00:00.000Z",
				appVersion: "1.0.0", packaged: true,
				installPath: "C:\\Lumira",
			}),
		})));
		render(<BuildIdentityPanel />);
		await waitFor(() => expect(screen.getByText("d3eb157")).toBeTruthy());
		expect(screen.getByText("1.0.0")).toBeTruthy();
		expect(screen.getByText("2026-12-31T00:00:00.000Z")).toBeTruthy();
		expect(screen.getByText("C:\\Lumira")).toBeTruthy();
		expect(screen.getByText("packaged")).toBeTruthy();
	});

	it("reports unavailability instead of crashing", async () => {
		vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 502, json: async () => ({}) })));
		render(<BuildIdentityPanel />);
		await waitFor(() => expect(screen.getByText(/unavailable/i)).toBeTruthy());
	});
});
