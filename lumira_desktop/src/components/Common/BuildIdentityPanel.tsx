import { useEffect, useState } from "react";
import { api, type JsonObject } from "../../api/client";

function text(value: unknown): string {
	return typeof value === "string" && value.trim() ? value : "unknown";
}

export function BuildIdentityPanel() {
	const [info, setInfo] = useState<JsonObject | null>(null);
	const [failed, setFailed] = useState(false);
	useEffect(() => {
		let cancelled = false;
		api.localBuildInfo()
			.then((result) => { if (!cancelled) setInfo(result); })
			.catch(() => { if (!cancelled) setFailed(true); });
		return () => { cancelled = true; };
	}, []);
	return <section className="settings-capability-status" aria-label="Build identity">
		<h3>Build identity</h3>
		{failed && <p>Build information is unavailable in this runtime.</p>}
		{info && <div className="settings-list">
			<p>Version: <strong>{text(info.appVersion ?? info.version)}</strong>{info.dirty === true ? " (built from uncommitted changes)" : ""}</p>
			<p>Source commit: <strong>{text(info.commitShort ?? info.commit)}</strong></p>
			<p>Built: <strong>{text(info.builtAt)}</strong></p>
			<p>Install path: <strong>{text(info.installPath)}</strong></p>
			<p>Package: <strong>{info.packaged === true ? "packaged" : "development"}</strong></p>
		</div>}
	</section>;
}

export default BuildIdentityPanel;
