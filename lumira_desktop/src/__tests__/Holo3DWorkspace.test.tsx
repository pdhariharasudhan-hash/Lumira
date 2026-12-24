import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { Holo3DWorkspace } from "../components/Common/Holo3DWorkspace";
import { explodeParts, faceDetails, projectScene, boundingSize, type HoloPart, type Vec3 } from "../geometry/holoScene";

vi.mock("../api/client", () => ({ api: { v9Creation: vi.fn() } }));
afterEach(() => { cleanup(); vi.resetAllMocks(); vi.restoreAllMocks(); });

const cuboid = {
	success: true,
	shape: "cuboid",
	dimensions: [6, 4, 5],
	vertices: [
		[0, 0, 0], [6, 0, 0], [6, 4, 0], [0, 4, 0],
		[0, 0, 5], [6, 0, 5], [6, 4, 5], [0, 4, 5],
	],
	faces: [[1, 2, 3, 4], [5, 6, 7, 8], [1, 2, 6, 5], [2, 3, 7, 6], [3, 4, 8, 7], [4, 1, 5, 8]],
	volume: 120,
	edges: 12,
};
const pyramid = {
	success: true,
	shape: "pyramid",
	dimensions: [6, 4, 5],
	vertices: [[0, 0, 0], [6, 0, 0], [6, 4, 0], [0, 4, 0], [3, 2, 5]],
	faces: [[1, 2, 3, 4], [1, 2, 5], [2, 3, 5], [3, 4, 5], [4, 1, 5]],
	volume: 40,
	edges: 8,
};

it("builds an interactive preview and reports honest adapter limits", async () => {
	vi.mocked(api.v9Creation).mockResolvedValue(cuboid);
	render(<Holo3DWorkspace />);
	fireEvent.click(screen.getByRole("button", { name: "Build 3D preview" }));
	const preview = await screen.findByRole("img", { name: "Interactive Holo3D workspace preview" });
	expect(preview.querySelectorAll("polygon").length).toBe(6);
	expect(api.v9Creation).toHaveBeenCalledWith("/mesh", "POST", { shape: "cuboid", width: 6, depth: 4, height: 5 });
	expect(screen.getByText(/AR\/VR and external holographic-display adapters require dedicated hardware/)).toBeTruthy();
	expect(screen.getByText(/Volume: 120\.00 cubic units/)).toBeTruthy();
});

it("assembles a translated second part and separates it in exploded view", async () => {
	vi.mocked(api.v9Creation).mockResolvedValueOnce(cuboid).mockResolvedValueOnce(pyramid);
	render(<Holo3DWorkspace />);
	fireEvent.click(screen.getByRole("checkbox", { name: /Two-part assembly preview/ }));
	fireEvent.click(screen.getByRole("button", { name: "Build 3D preview" }));
	await screen.findByRole("img", { name: "Interactive Holo3D workspace preview" });
	expect(api.v9Creation).toHaveBeenCalledTimes(2);
	expect(screen.getByText(/Parts: 2/)).toBeTruthy();
	fireEvent.change(screen.getByLabelText(/Exploded view/), { target: { value: "100" } });
	const preview = screen.getByRole("img", { name: "Interactive Holo3D workspace preview" });
	const before = preview.querySelector("polygon")?.getAttribute("points");
	fireEvent.change(screen.getByLabelText(/Yaw/), { target: { value: "90" } });
	expect(preview.querySelector("polygon")?.getAttribute("points")).not.toBe(before);
});

it("inspects a clicked face and shows vertex and edge measurements", async () => {
	vi.mocked(api.v9Creation).mockResolvedValue(cuboid);
	render(<Holo3DWorkspace />);
	fireEvent.click(screen.getByRole("button", { name: "Build 3D preview" }));
	const preview = await screen.findByRole("img", { name: "Interactive Holo3D workspace preview" });
	fireEvent.click(preview.querySelector("polygon") as Element);
	expect(await screen.findByText(/Face inspection/)).toBeTruthy();
	expect(screen.getAllByText(/units/).length).toBeGreaterThan(0);
	fireEvent.click(screen.getByRole("button", { name: "Close inspection" }));
	expect(screen.queryByText(/Face inspection/)).toBeNull();
});

it("scene math: explode separates parts, bounds and face details are consistent", () => {
	const part: HoloPart = {
		id: "p1",
		label: "test",
		vertices: [[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0]] as Vec3[],
		faces: [[1, 2, 3, 4]],
		explodeDir: [1, 0, 0],
	};
	const exploded = explodeParts([part], 4);
	expect(exploded[0].vertices[0][0]).toBeGreaterThan(part.vertices[0][0]);
	expect(boundingSize([part])).toEqual([2, 2, 0]);
	const details = faceDetails(part, 0);
	expect(details?.edges.length).toBe(4);
	expect(details?.edges[0].length).toBeCloseTo(2);
	const scene = projectScene([part], { yaw: 0, pitch: 0, zoom: 100, panX: 0, panY: 0 }, 200, 200);
	expect(scene.polygons.length).toBe(1);
	expect(scene.vertexPoints.length).toBe(4);
});
