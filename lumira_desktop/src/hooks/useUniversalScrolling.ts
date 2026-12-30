import { useEffect, type RefObject } from "react";

const MARK = "data-lumira-scroll";
const EDITABLE_SELECTOR = "input, textarea, select, [contenteditable], .xterm, .xterm-viewport, [data-terminal], [role='textbox']";
const KNOWN_SCROLLERS = ".nav-items, .chat-list, .conversation, .workspace-page, .dev-content, .dev-secondary, .accordion-body, .utility-popover, pre, .entity-list, .memory-results, .result-details";

const LINE_STEP = 48;

function isEditableTarget(target: EventTarget | null): boolean {
	if (!(target instanceof Element)) return false;
	return target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement
		|| target instanceof HTMLSelectElement || (target instanceof HTMLElement && target.isContentEditable)
		|| target.closest(EDITABLE_SELECTOR) !== null;
}

function overflowsY(el: HTMLElement): boolean {
	const style = window.getComputedStyle(el);
	const overflowY = style.overflowY || style.overflow;
	if (!overflowY || (overflowY !== "auto" && overflowY !== "scroll")) return false;
	return el.scrollHeight > el.clientHeight + 1;
}

function labelFor(el: HTMLElement): string {
	const explicit = el.getAttribute("aria-label");
	if (explicit) return explicit;
	const heading = el.querySelector("h1, h2, h3, h4");
	if (heading?.textContent?.trim()) return `Scrollable region: ${heading.textContent.trim().slice(0, 80)}`;
	const className = typeof el.className === "string" ? el.className.trim().split(/\s+/)[0] : "";
	return className ? `Scrollable region: ${className}` : "Scrollable region";
}

function unmarkRegion(el: Element): void {
	el.removeAttribute(MARK);
	const auto = el.getAttribute("data-lumira-scroll-auto");
	if (auto) {
		for (const attr of auto.split(",")) el.removeAttribute(attr);
		el.removeAttribute("data-lumira-scroll-auto");
	}
}

function mark(el: HTMLElement): void {
	el.setAttribute(MARK, "");
	const auto: string[] = [];
	if (!el.hasAttribute("tabindex") && el.tabIndex < 0) { el.tabIndex = 0; auto.push("tabindex"); }
	if (!el.hasAttribute("role")) { el.setAttribute("role", "region"); auto.push("role"); }
	if (!el.hasAttribute("aria-label")) { el.setAttribute("aria-label", labelFor(el)); auto.push("aria-label"); }
	if (auto.length) el.setAttribute("data-lumira-scroll-auto", auto.join(","));
}

function resolveScroller(root: HTMLElement, active: Element | null): HTMLElement | null {
	if (active) {
		const own = active instanceof HTMLElement && active.hasAttribute(MARK) ? active : null;
		const ancestor = active.closest(`[${MARK}]`);
		const found = own ?? (ancestor instanceof HTMLElement ? ancestor : null);
		if (found && root.contains(found)) return found;
	}
	for (const selector of [".workspace-page", ".conversation", ".dev-content"]) {
		const candidate = root.querySelector<HTMLElement>(`${selector}[${MARK}]`);
		if (candidate) return candidate;
	}
	return root.querySelector<HTMLElement>(`[${MARK}]`);
}

function scrollBy(el: HTMLElement, delta: number): void {
	const max = Math.max(0, el.scrollHeight - el.clientHeight);
	el.scrollTop = Math.max(0, Math.min(el.scrollTop + delta, max));
}

/**
 * Makes every vertically overflowing region inside `root` keyboard
 * accessible and gives Arrow/Page/Home/End keys a deterministic scroll
 * target: the scroll region containing focus, or the primary workspace
 * region when nothing scrollable is focused. Native wheel/trackpad
 * scrolling is untouched; editable elements keep native key behavior.
 */
export function useUniversalScrolling(rootRef: RefObject<HTMLElement | null>, refreshKey?: unknown): void {
	useEffect(() => {
		const root = rootRef.current;
		if (!root) return;

		const observed = new Set<Element>();
		const observers: ResizeObserver[] = [];
		const supportsResizeObserver = typeof ResizeObserver !== "undefined";
		const raf: (cb: FrameRequestCallback) => number = typeof window.requestAnimationFrame === "function"
			? window.requestAnimationFrame.bind(window)
			: (cb) => window.setTimeout(() => cb(0), 16);
		let scanScheduled = false;

		const evaluate = (el: Element): void => {
			if (!(el instanceof HTMLElement)) return;
			if (el.closest(EDITABLE_SELECTOR)) return;
			const scrollable = overflowsY(el);
			if (scrollable && !el.hasAttribute(MARK)) mark(el);
			if (!scrollable && el.hasAttribute(MARK)) unmarkRegion(el);
		};

		const scan = (full: boolean) => {
			const candidates = new Set<Element>();
			for (const el of root.querySelectorAll(KNOWN_SCROLLERS)) candidates.add(el);
			for (const el of root.querySelectorAll(`[${MARK}]`)) candidates.add(el);
			if (full) {
				for (const el of root.querySelectorAll("*")) {
					const style = window.getComputedStyle(el);
					if (style.overflowY === "auto" || style.overflowY === "scroll") candidates.add(el);
				}
			}
			for (const el of candidates) evaluate(el);
			for (const el of root.querySelectorAll(KNOWN_SCROLLERS)) {
				if (!supportsResizeObserver || observed.has(el)) continue;
				observed.add(el);
				const observer = new ResizeObserver(() => scheduleScan(true));
				observer.observe(el);
				observers.push(observer);
			}
		};

		const scheduleScan = (full: boolean) => {
			if (scanScheduled) return;
			scanScheduled = true;
			raf(() => {
				scanScheduled = false;
				scan(full);
			});
		};

		scan(true);
		const mutationObserver = new MutationObserver(() => scheduleScan(false));
		mutationObserver.observe(root, { childList: true, subtree: true });
		const onResize = () => scheduleScan(true);
		window.addEventListener("resize", onResize);

		const onKeyDown = (event: KeyboardEvent) => {
			if (event.ctrlKey || event.metaKey || event.altKey) return;
			const key = event.key;
			const handled = key === "ArrowUp" || key === "ArrowDown" || key === "PageUp" || key === "PageDown" || key === "Home" || key === "End";
			if (!handled) return;
			const target = event.target instanceof Element ? event.target : null;
			if (isEditableTarget(target) || (target && target.closest(EDITABLE_SELECTOR))) return;
			const scroller = resolveScroller(root, target);
			if (!scroller) return;
			event.preventDefault();
			const view = scroller.clientHeight;
			if (key === "ArrowUp") scrollBy(scroller, -LINE_STEP);
			else if (key === "ArrowDown") scrollBy(scroller, LINE_STEP);
			else if (key === "PageUp") scrollBy(scroller, -Math.max(view * 0.9, LINE_STEP));
			else if (key === "PageDown") scrollBy(scroller, Math.max(view * 0.9, LINE_STEP));
			else if (key === "Home") scroller.scrollTop = 0;
			else scroller.scrollTop = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
		};
		window.addEventListener("keydown", onKeyDown);

		return () => {
			window.removeEventListener("keydown", onKeyDown);
			window.removeEventListener("resize", onResize);
			mutationObserver.disconnect();
			for (const observer of observers) observer.disconnect();
		};
	}, [rootRef, refreshKey]);
}
