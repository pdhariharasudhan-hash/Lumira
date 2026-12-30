import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useRef } from "react";
import { useUniversalScrolling } from "../hooks/useUniversalScrolling";

function makeScrollable(el: HTMLElement, scrollHeight: number, clientHeight: number) {
	Object.defineProperty(el, "scrollHeight", { configurable: true, value: scrollHeight });
	Object.defineProperty(el, "clientHeight", { configurable: true, value: clientHeight });
}

function Harness({ children }: { children?: React.ReactNode }) {
	const ref = useRef<HTMLElement>(null);
	useUniversalScrolling(ref);
	return <main ref={ref} data-testid="shell">{children}</main>;
}

afterEach(cleanup);

describe("useUniversalScrolling", () => {
	it("marks overflowing scroll regions as keyboard-accessible", () => {
		const { getByTestId } = render(
			<Harness>
				<div className="workspace-page" data-testid="page" style={{ overflowY: "auto" }} />
			</Harness>,
		);
		const page = getByTestId("page");
		makeScrollable(page, 1000, 400);
		// Re-render to trigger a fresh scan via mutation observer path is async;
		// force a window resize which schedules a full scan.
		fireEvent(window, new Event("resize"));
		return new Promise<void>((resolve) => setTimeout(() => {
			expect(page.getAttribute("data-lumira-scroll")).not.toBeNull();
			expect(page.getAttribute("role")).toBe("region");
			expect(page.getAttribute("tabindex")).toBe("0");
			expect(page.getAttribute("aria-label")).toBeTruthy();
			resolve();
		}, 30));
	});

	it("does not mark regions that fit", () => {
		const { getByTestId } = render(
			<Harness>
				<div className="workspace-page" data-testid="page" style={{ overflowY: "auto" }} />
			</Harness>,
		);
		const page = getByTestId("page");
		makeScrollable(page, 100, 400);
		fireEvent(window, new Event("resize"));
		return new Promise<void>((resolve) => setTimeout(() => {
			expect(page.hasAttribute("data-lumira-scroll")).toBe(false);
			expect(page.hasAttribute("tabindex")).toBe(false);
			resolve();
		}, 30));
	});

	it("scrolls the focused region with arrow keys, PageUp/Down and Home/End", () => {
		const { getByTestId } = render(
			<Harness>
				<div className="workspace-page" data-testid="page" style={{ overflowY: "auto" }} />
				<div className="nav-items" data-testid="nav" style={{ overflowY: "auto" }} />
			</Harness>,
		);
		const page = getByTestId("page");
		const nav = getByTestId("nav");
		makeScrollable(page, 2000, 500);
		makeScrollable(nav, 900, 300);
		fireEvent(window, new Event("resize"));
		return new Promise<void>((resolve) => setTimeout(() => {
			page.focus();
			fireEvent.keyDown(page, { key: "ArrowDown" });
			expect(page.scrollTop).toBe(48);
			fireEvent.keyDown(page, { key: "PageDown" });
			expect(page.scrollTop).toBe(48 + 450);
			fireEvent.keyDown(page, { key: "End" });
			expect(page.scrollTop).toBe(1500);
			fireEvent.keyDown(page, { key: "Home" });
			expect(page.scrollTop).toBe(0);
			// Focused nav region scrolls independently.
			nav.focus();
			fireEvent.keyDown(nav, { key: "ArrowDown" });
			expect(nav.scrollTop).toBe(48);
			expect(page.scrollTop).toBe(0);
			resolve();
		}, 30));
	});

	it("does not hijack keys inside editable elements", () => {
		const { getByTestId } = render(
			<Harness>
				<div className="workspace-page" data-testid="page" style={{ overflowY: "auto" }}>
					<textarea data-testid="note" />
				</div>
			</Harness>,
		);
		const page = getByTestId("page");
		const note = getByTestId("note");
		makeScrollable(page, 2000, 500);
		fireEvent(window, new Event("resize"));
		return new Promise<void>((resolve) => setTimeout(() => {
			note.focus();
			fireEvent.keyDown(note, { key: "ArrowDown" });
			expect(page.scrollTop).toBe(0);
			resolve();
		}, 30));
	});

	it("ignores modified key combos so shortcuts keep working", () => {
		const { getByTestId } = render(
			<Harness>
				<div className="workspace-page" data-testid="page" style={{ overflowY: "auto" }} />
			</Harness>,
		);
		const page = getByTestId("page");
		makeScrollable(page, 2000, 500);
		fireEvent(window, new Event("resize"));
		return new Promise<void>((resolve) => setTimeout(() => {
			page.focus();
			fireEvent.keyDown(page, { key: "ArrowDown", ctrlKey: true });
			expect(page.scrollTop).toBe(0);
			resolve();
		}, 30));
	});
});
