export type JsonObject = Record<string, unknown>;

export class ApiError extends Error {
	readonly status: number;
	readonly body: JsonObject;

	constructor(message: string, status: number, body: JsonObject) {
		super(message);
		this.status = status;
		this.body = body;
		this.name = "ApiError";
	}
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
	const response = await fetch(path, init);
	const body = (await response.json().catch(() => ({}))) as JsonObject;
	if (!response.ok) {
		const detail = body.detail;
		const message = typeof detail === "string"
			? detail
			: typeof detail === "object" && detail !== null
				? String((detail as JsonObject).message ?? (detail as JsonObject).code ?? `Request failed (${response.status})`)
				: String(body.message ?? body.error ?? `Request failed (${response.status})`);
		throw new ApiError(message, response.status, body);
	}
	return body as T;
}

async function requestText(path: string): Promise<string> {
  const response = await fetch(path);
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new ApiError(detail || `Request failed (${response.status})`, response.status, {});
  }
  return response.text();
}

async function requestBlob(path: string): Promise<Blob> {
	const response = await fetch(path);
	if (!response.ok) {
		const body = (await response.json().catch(() => ({}))) as JsonObject;
		throw new ApiError(String(body.detail ?? `Request failed (${response.status})`), response.status, body);
	}
	return response.blob();
}

function json(method: string, body: unknown): RequestInit {
	return {
		method,
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify(body),
	};
}

export const api = {
    visionAnalyze: (image:string,prompt?:string) => request<JsonObject>("/vision/analyze",json("POST",{image,prompt})),
    visionIdentify: (image:string) => request<JsonObject>("/vision/components/identify",json("POST",{image})),
    visionStatus: () => request<JsonObject>("/vision/status"),
    aiSettingsStatus: () => request<JsonObject>("/ai-settings/status"),
    aiSettingsSelect: (role:string,model:string) => request<JsonObject>("/ai-settings/select",json("POST",{role,model,confirmed:true})),
    aiSettingsClear: (role:string) => request<JsonObject>("/ai-settings/clear",json("POST",{role,confirmed:true})),
    aiSettingsTest: (role:string) => request<JsonObject>("/ai-settings/test",json("POST",{role,confirmed:true})),
    getPersonality: () => request<JsonObject>("/personality"),
    setPersonality: (mode:string) => request<JsonObject>("/personality",json("PUT",{mode,confirmed:true})),

    v9SelectedBackup: async (stores:string[]) => {const response=await fetch("/v9-assurance/selected-backup",json("POST",{stores,confirmed:true}));if(!response.ok||!response.headers.get("content-type")?.includes("application/zip"))throw new Error("Verified backup unavailable.");return response.blob();},
    v9Portfolio: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-portfolio"+path,data===undefined?{method}:json(method,data)),
    v9Trace: (path:string) => request<JsonObject>("/v9-trace"+path,{method:"GET"}),
    v9Insights: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-insights"+path,data===undefined?{method}:json(method,data)),
    v9Skills: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-skills"+path,data===undefined?{method}:json(method,data)),
    v9Creation: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-creation"+path,data===undefined?{method}:json(method,data)),
    v9Assurance: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-assurance"+path,data===undefined?{method}:json(method,data)),
    v9BackupRehearsal: (file:File) => {const form=new FormData();form.append("file",file);form.append("confirmed","true");return request<JsonObject>("/v9-assurance/backup-rehearsal",{method:"POST",body:form});},
    v9Tools: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/v9-tools"+path,data===undefined?{method}:json(method,data)),
    projectWorkshop: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/project-workshop"+path,data===undefined?{method}:json(method,data)),
    commandCenter: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/command-center"+path,data===undefined?{method}:json(method,data)),
    removeImportedMemory: (id:string) => request<JsonObject>("/personal-os/memory/"+encodeURIComponent(id)+"/remove",json("POST",{confirmed:true})),
    buildRevisionApp: (data:JsonObject) => request<JsonObject>("/revision-builder/develop",json("POST",data)),
    studyGrid: (rows:string[]) => request<JsonObject>("/study-grid/solve",json("POST",{rows})),
    localShapeRecognition: (file:File) => {const form=new FormData();form.append("image",file);form.append("confirmed","true");return request<JsonObject>("/local-voice-device/shapes",{method:"POST",body:form});},
    localVoiceDevice: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/local-voice-device"+path,data===undefined?{method}:json(method,data)),
    localSpeechRecording: (path:string,file:File,language?:string) => {const form=new FormData();form.append("audio",file);form.append("confirmed","true");if(language)form.append("language",language);return request<JsonObject>("/local-voice-device"+path,{method:"POST",body:form});},
    desktopTools: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/desktop-tools"+path,data===undefined?{method}:json(method,data)),
    milestoneStudio: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/milestone-studio"+path,data===undefined?{method}:json(method,data)),
    voiceActivity: (file:File) => {const form=new FormData();form.append("audio",file);return request<JsonObject>("/milestone-studio/voice-activity",{method:"POST",body:form});},
    agentPlan: (data:JsonObject,execute=false) => request<JsonObject>("/local-operations/agent-plan"+(execute?"/execute":""),json("POST",data)),
    localWorkbench: (path:string,method="GET",data?:JsonObject) => request<JsonObject>("/local-workbench"+path,data===undefined?{method}:json(method,data)),
    personalDailyBriefing: (offset: number) => request<JsonObject>("/personal-os/briefing?offset_minutes="+offset),
    personalCheckIn: (offset: number) => request<JsonObject>("/personal-os/check-in",json("POST",{offset_minutes:offset,hour:7})),
    personalMemories: (q="") => request<JsonObject>("/personal-os/memory?q="+encodeURIComponent(q)),
    personalMemoryGraph: () => request<JsonObject>("/personal-os/graph"),
    savePersonalMemory: (body: JsonObject) => request<JsonObject>("/personal-os/memory",json("POST",body)),
    removePersonalMemory: (id: string) => request<JsonObject>("/personal-os/memory/"+encodeURIComponent(id)+"/remove",json("POST",{confirmed:true})),
    setPersonalDeadline: (id: string,due_at:string|null) => request<JsonObject>("/todos/"+encodeURIComponent(id)+"/deadline",json("PATCH",{due_at})),
	health: () => request<JsonObject>("/health"),
	getAiMode: () => request<JsonObject>("/ai-mode"),
	setAiMode: (mode: "offline" | "hybrid" | "cloud") => request<JsonObject>("/ai-mode", json("PUT", { mode })),
	setCloudEnabled: (cloud_enabled: boolean) => request<JsonObject>("/ai-mode/cloud", json("PUT", { cloud_enabled })),
	providerStatus: () => request<JsonObject>("/providers/status"),
	autonomyPermissions: () => request<JsonObject>("/autonomy/permissions"),
	revokeAutonomyPermissions: () => request<JsonObject>("/autonomy/permissions/revoke-all", {method:"POST"}),
	securityPreflight: (instruction: string) => request<JsonObject>("/security/preflight", json("POST", {instruction})),
	securityAuditSummary: () => request<JsonObject>("/security/audit/summary?limit=50"),
	resourceRuntime: () => request<JsonObject>("/resources/runtime"),
	resourcePolicy: () => request<JsonObject>("/resources/policy"),
	intelligenceStatus: () => request<JsonObject>("/intelligence/status"),
	intelligenceHistory: (limit = 20, sessionId?: string) => request<JsonObject>(`/intelligence/history?limit=${limit}${sessionId ? `&session_id=${encodeURIComponent(sessionId)}` : ""}`),
	analyzeInput: (text: string) => request<JsonObject>("/intelligence/analyze", json("POST", { text })),
	analyzeImage: (image_base64: string, prompt: string, saveArtifact = false) => request<JsonObject>("/images/analyze", json("POST", { image_base64, prompt, save_artifact: saveArtifact })),
	listModes: (sessionId?: string) => request<JsonObject>(`/modes${sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : ""}`),
	selectMode: (session_id: string, mode_id: string) => request<JsonObject>("/modes/select", json("POST", { session_id, mode_id })),
	listFeatures: () => request<JsonObject>("/features"),
	previewWorkflowPlan: (steps: string[]) => request<JsonObject>("/runs/optimize-plan", json("POST", { steps })),
	researchAnalytics: (kind: "trends" | "graph", filters: { limit: number; tag?: string; project_id?: string }) => request<JsonObject>(`/research-library/${kind}?${new URLSearchParams({ limit: String(filters.limit), ...(filters.tag ? { tag: filters.tag } : {}), ...(filters.project_id ? { project_id: filters.project_id } : {}) })}`),
	actualAgentOutcomeReview: () => request<JsonObject>("/agents/outcome-review"),
	storeAgentMessages: (messages: { sender: string; recipient: string; content: string }[]) => request<JsonObject>("/agents/mailbox", json("POST", { messages })),
	agentInbox: (recipient: string, offset = 0) => request<JsonObject>(`/agents/mailbox/${encodeURIComponent(recipient)}?limit=50&offset=${offset}`),
	acknowledgeAgentMessage: (recipient: string, id: string) => request<JsonObject>(`/agents/mailbox/${encodeURIComponent(recipient)}/${encodeURIComponent(id)}/acknowledge`, { method: "POST" }),
	listAgents: () => request<JsonObject>("/agents"),
	collaborateAgents: (tasks: { agent: string; task: string }[]) => request<JsonObject>("/agents/collaborate", json("POST", { tasks })),
	evaluateAgentOutcomes: (results: JsonObject[]) => request<JsonObject>("/agents/evaluate", json("POST", { results })),
	optimizeAgentOutcomes: (results: JsonObject[]) => request<JsonObject>("/agents/optimize", json("POST", { results })),
	dispatchAgent: (task: string, agent_name?: string) => request<JsonObject>("/agents/dispatch", json("POST", { task, ...(agent_name ? { agent_name } : {}) })),
	listBackgroundTasks: (status?: string, limit = 100) => request<JsonObject>("/background-tasks?limit=" + limit + (status ? "&status=" + encodeURIComponent(status) : "")),
	createBackgroundTask: (task: string, agent_name?: string) => request<JsonObject>("/background-tasks", json("POST", { task, ...(agent_name ? { agent_name } : {}) })),
	getBackgroundTask: (taskId: string) => request<JsonObject>("/background-tasks/" + encodeURIComponent(taskId)),
	developmentStatus: () => request<JsonObject>("/development/status"),
	developmentAudit: (input: JsonObject) => request<JsonObject>("/development/audit", json("POST", input)),
	developmentPlan: (input: JsonObject) => request<JsonObject>("/development/plan", json("POST", input)),
	developmentProgram: (programId: string) => request<JsonObject>("/development/programs/" + encodeURIComponent(programId)),
	developmentExecuteNext: (input: JsonObject) => request<JsonObject>("/development/execute-next", json("POST", input)),
	localDevelopmentWorkerStatus: () => request<JsonObject>("/development/local-worker/status"),
	startLocalDevelopmentWorker: (input: JsonObject) => request<JsonObject>("/development/local-worker/start", json("POST", input)),
	pauseLocalDevelopmentWorker: (input: JsonObject) => request<JsonObject>("/development/local-worker/pause", json("POST", input)),
	resumeLocalDevelopmentWorker: (input: JsonObject) => request<JsonObject>("/development/local-worker/resume", json("POST", input)),
	stopLocalDevelopmentWorker: (input: JsonObject) => request<JsonObject>("/development/local-worker/stop", json("POST", input)),
	rollbackLocalDevelopmentWorker: (input: JsonObject) => request<JsonObject>("/development/local-worker/rollback", json("POST", input)),
	learningLoopStatus: (projectId?: string) => request<JsonObject>("/system/learning/status" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	reviewKnowledge: (id: string, approved: boolean) => request<JsonObject>(`/system/learning/knowledge/${encodeURIComponent(id)}/review`, json("POST", {approved})),
	searchReviewedKnowledge: (q: string) => request<JsonObject>(`/system/learning/knowledge/reviewed?limit=20&q=${encodeURIComponent(q)}`),
	learningRegistry: (limit = 20, offset = 0) => request<JsonObject>(`/system/learning/registry?limit=${limit}&offset=${offset}`),
	registerLearningSkill: (input: { name: string; evidence: string[]; approved: boolean; source_experience_ids: string[] }) => request<JsonObject>("/system/learning/skills", json("POST", input)),
	registerKnowledgeUpdate: (input: { topic: string; observation: string; source: string; approved: boolean; source_experience_ids: string[] }) => request<JsonObject>("/system/learning/knowledge", json("POST", input)),
	learningPatterns: (projectId?: string) => request<JsonObject>("/system/learning/patterns" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	learningRecommendation: (projectId?: string) => request<JsonObject>("/system/learning/recommendation" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	learningGuidance: (projectId?: string) => request<JsonObject>("/system/learning/guidance" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	learningPolicy: (projectId?: string) => request<JsonObject>("/system/learning/policy" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	learningFailureGuard: (projectId?: string) => request<JsonObject>("/system/learning/failure-guard" + (projectId ? "?project_id=" + encodeURIComponent(projectId) : "")),
	activateFeature: (featureId: string) => request<JsonObject>(`/features/${encodeURIComponent(featureId)}/activate`, { method: "POST" }),
	deactivateFeature: (featureId: string) => request<JsonObject>(`/features/${encodeURIComponent(featureId)}/deactivate`, { method: "POST" }),
	listCalendarEvents: (start: string, end: string) => request<JsonObject>(`/calendar?include_cancelled=true&${new URLSearchParams({start_at: start, end_at: end})}`),
	saveCalendarEvent: (data: {title: string; start_at: string; end_at: string}, id?: string) => request<JsonObject>(id ? `/calendar/${encodeURIComponent(id)}` : "/calendar", json(id ? "PATCH" : "POST", data)),
	cancelCalendarEvent: (id: string) => request<JsonObject>(`/calendar/${encodeURIComponent(id)}/cancel`, {method: "POST"}),
	monthlyBudget: (month: string) => request<JsonObject>("/personal-budget?month=" + encodeURIComponent(month)),
	addBudgetEntry: (entry: {kind: string; amount_minor: number; category: string; day: string; note: string}) => request<JsonObject>("/personal-budget", json("POST", entry)),
	voidBudgetEntry: (id: string) => request<JsonObject>(`/personal-budget/${encodeURIComponent(id)}/void`, {method: "POST"}),
	listReminders: () => request<JsonObject>("/reminders"),
	createReminder: (message: string, due_at: string) => request<JsonObject>("/reminders", json("POST", {message, due_at})),
	checkDueReminders: () => request<JsonObject>("/reminders/check-due", {method: "POST"}),
	cancelReminder: (id: string) => request<JsonObject>(`/reminders/${encodeURIComponent(id)}/cancel`, {method: "POST"}),
	listNotifications: () => request<JsonObject>("/notifications"),
	markNotificationRead: (id: string) => request<JsonObject>(`/notifications/${encodeURIComponent(id)}/read`, {method: "POST"}),
	markAllNotificationsRead: () => request<JsonObject>("/notifications/read-all", {method: "POST"}),
	listDocuments: (query = "") => request<JsonObject>(query ? `/personal-library/search?item_type=document&limit=20&q=${encodeURIComponent(query)}` : "/personal-library?item_type=document&limit=20"),
	uploadDocument: (file: File) => {const form = new FormData(); form.append("file", file); return request<JsonObject>("/knowledge/documents", {method: "POST", body: form});},
	generateOfficeDocument: (payload: JsonObject) => request<JsonObject>("/knowledge/documents/generate", json("POST", payload)),
	renameDocument: (id: string, title: string) => request<JsonObject>(`/personal-library/${encodeURIComponent(id)}`, json("PATCH", {title})),
	listTodos: () => request<JsonObject>("/todos"),
	getTaskPriorityPreference: () => request<JsonObject>("/personal-preferences/task-priority"),
	setTaskPriorityPreference: (value: string) => request<JsonObject>("/personal-preferences", json("PUT", {key: "personal_task_default_priority", value})),
	clearTaskPriorityPreference: () => request<JsonObject>("/personal-preferences/personal_task_default_priority", {method: "DELETE"}),
	createTodo: (input: {title: string; priority?: string; blocker?: string}) => request<JsonObject>("/todos", json("POST", input)),
	updateTodoProgress: (id: string, progress: number) => request<JsonObject>(`/todos/${encodeURIComponent(id)}/progress`, json("PATCH", {progress})),
	resolveTodoBlocker: (id: string) => request<JsonObject>(`/todos/${encodeURIComponent(id)}/resolve-blocker`, {method: "POST"}),
	listNotes: () => request<JsonObject>("/notepad"),
	createNote: (title: string, content: string) => request<JsonObject>("/notepad", json("POST", { title, content })),
	updateNote: (noteId: string, content: string) => request<JsonObject>(`/notepad/${encodeURIComponent(noteId)}`, json("PATCH", { content })),
	deleteNote: (noteId: string) => request<JsonObject>(`/notepad/${encodeURIComponent(noteId)}`, { method: "DELETE" }),
	sessionSummary: () => request<JsonObject>("/sessions/summary"),
	searchSessions: (query: string, filters: { status?: string; project_id?: string; limit?: number } = {}) => { const params = new URLSearchParams({ q: query }); for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value)); return request<JsonObject>(`/sessions/search?${params.toString()}`); },
	exportSessions: (filters: { status?: string; project_id?: string; include_recent_messages?: boolean; limit?: number } = {}) => { const params = new URLSearchParams(); for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value)); return request<JsonObject>(`/sessions/export${params.size ? `?${params.toString()}` : ""}`); },
	downloadDataBackup: () => requestBlob("/data/backup"),
	restoreDataBackup: (file: File) => {
		const form = new FormData();
		form.append("file", file);
		return request<JsonObject>("/data/restore", { method: "POST", body: form });
	},
	getSessionHealth: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/health`),
	getSessionWorkflows: (sessionId: string, limit = 50) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/related-workflows?limit=${limit}`),
	createSession: (workspace_id = "default", project_id?: string) =>
		request<JsonObject>("/sessions", json("POST", { workspace_id, ...(project_id ? { project_id } : {}) })),
	listSessions: (limit = 100) => request<{ sessions: JsonObject[] }>(`/sessions?limit=${limit}`),
	getSession: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}`),
	createRecoverySnapshot: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/recovery-snapshot`, { method: "POST" }),
	updateSessionContext: (sessionId: string, updates: JsonObject) =>
		request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/context`, json("PATCH", updates)),
	resumeSession: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/resume`, { method: "POST" }),
	pauseSession: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/pause`, { method: "POST" }),
	closeSession: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/close`, { method: "POST" }),
	deleteSession: (sessionId: string) => request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" }),
	command: (input: string, session_id?: string) =>
		request<JsonObject>("/command", json("POST", { input, session_id, workspace_id: "default" })),
	cancelBrainExecution: (sessionId: string) => request<JsonObject>(`/brain/cancel/${encodeURIComponent(sessionId)}`, { method: "POST" }),
	listProjects: () => request<JsonObject>("/projects"),
	projectSummary: () => request<JsonObject>("/projects/summary"),
	searchProjects: (query: string, limit = 30) => request<JsonObject>(`/projects/search?q=${encodeURIComponent(query)}&limit=${limit}`),
	projectHealth: (project: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/health`),
	projectIntegrity: (project: string, version?: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/integrity${version ? `?version=${encodeURIComponent(version)}` : ""}`),
	projectSecurityReview: (project: string, version?: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/security-review${version ? `?version=${encodeURIComponent(version)}` : ""}`),
	projectReadinessAudit: (project: string, version?: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/readiness-audit${version ? `?version=${encodeURIComponent(version)}` : ""}`),
	projectManifest: (project: string, version?: string, limit = 200) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/manifest?limit=${limit}${version ? `&version=${encodeURIComponent(version)}` : ""}`),
	compareProjectVersions: (project: string, left: string, right: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/compare-versions?left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}`),
	getProjectVersions: (project: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}`),
	getProjectVersion: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}`),
	getProjectFiles: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/files`),
	getProjectFile: (project: string, version: string, file: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/${encodeURIComponent(file)}`),
	getTerminalCommands: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/terminal/commands`),
	runTerminalCommand: (project: string, version: string, command_id: string, trusted_project = false) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/terminal/run`, json("POST", { project, version, command_id, trusted_project })),
	getTerminalRuns: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/terminal/runs`),
	getProjectPreview: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/preview`),
	registerProjectPreview: (project: string, version: string, url: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/preview`, json("POST", { project, version, url })),
	stopProjectPreview: (project: string, version: string) =>
		request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/preview/stop`, { method: "POST" }),
	createArtifact: (input: { type: string; content: string; source?: string; extension?: string }) =>
		request<JsonObject>("/artifacts", json("POST", input)),
	createBinaryArtifact: (input: { type: string; content_base64: string; source?: string; extension: string }) =>
		request<JsonObject>("/artifacts/binary", json("POST", input)),
	artifactContentUrl: (artifactId: string) => `/artifacts/${encodeURIComponent(artifactId)}/content`,
	getArtifactTextContent: (artifactId: string) => requestText(`/artifacts/${encodeURIComponent(artifactId)}/content`),
	deleteArtifact: (artifactId: string) => request<JsonObject>(`/artifacts/${encodeURIComponent(artifactId)}`, { method: "DELETE" }),
	listArtifacts: (includeArchived = false, filters: { artifact_type?: string; q?: string; limit?: number; offset?: number } = {}) => {
		const params = new URLSearchParams();
		if (includeArchived) params.set("include_archived", "true");
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value));
		return request<JsonObject>(`/artifacts${params.size ? `?${params.toString()}` : ""}`);
	},
	getArtifact: (artifactId: string) => request<JsonObject>(`/artifacts/${encodeURIComponent(artifactId)}`),
	artifactStats: () => request<JsonObject>("/artifacts/stats"),
	reconcileArtifactMemory: () => request<JsonObject>("/artifacts/reconcile-memory", { method: "POST" }),
	restoreArtifact: (artifactId: string) => request<JsonObject>(`/artifacts/${encodeURIComponent(artifactId)}/restore`, { method: "POST" }),
	archiveArtifact: (artifactId: string) => request<JsonObject>(`/artifacts/${encodeURIComponent(artifactId)}/archive`, { method: "POST" }),
	listGoals: (filters: { project_id?: string; status?: string; parent_goal_id?: string } = {}) => {
		const query = new URLSearchParams();
		for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value);
		return request<JsonObject>(`/goals${query.size ? `?${query.toString()}` : ""}`);
	},
	createGoal: (title: string, objective = "", parent_goal_id?: string, project_id?: string, deadline?: string) =>
		request<JsonObject>("/goals", json("POST", { title, objective, ...(parent_goal_id ? { parent_goal_id } : {}), ...(project_id ? { project_id } : {}), ...(deadline ? { deadline } : {}) })),
	decomposeGoal: (goalId: string, objectives: string[]) =>
		request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/decompose`, json("POST", { objectives })),
	getGoalTree: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/tree`),
	getGoalReadiness: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/readiness`),
	getGoalSummary: (projectId?: string) => request<JsonObject>(`/goals/summary${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
	getGoalIntelligence: (projectId?: string) => request<JsonObject>(`/goals/intelligence${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
	searchGoals: (query: string, filters: { project_id?: string; status?: string; limit?: number } = {}) => { const params = new URLSearchParams({ q: query }); for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value)); return request<JsonObject>(`/goals/search?${params.toString()}`); },
	getGoalTimeline: (days = 30, projectId?: string) => request<JsonObject>(`/goals/timeline?days=${days}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}`),
	getGoalNextActions: (projectId?: string) => request<JsonObject>(`/goals/next-actions${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
	getGoalMilestones: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/milestones`),
	addGoalMilestone: (goalId: string, title: string, deadline?: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/milestones`, json("POST", { title, ...(deadline ? { deadline } : {}) })),
	updateGoalMilestone: (goalId: string, milestoneId: string, status: "pending" | "in_progress" | "completed" | "blocked") => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/milestones/${encodeURIComponent(milestoneId)}?status=${status}`, { method: "PATCH" }),
	removeGoalMilestone: (goalId: string, milestoneId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/milestones/${encodeURIComponent(milestoneId)}`, { method: "DELETE" }),
	bulkUpdateGoals: (input: { goal_ids: string[]; status?: string; priority?: string; project_id?: string; set_project?: boolean }) => request<JsonObject>("/goals/bulk-update", json("POST", input)),
	archiveGoal: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/archive`, { method: "POST" }),
	restoreGoal: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/restore`, { method: "POST" }),
	duplicateGoal: (goalId: string, includeChildren = false) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/duplicate?include_children=${includeChildren}`, { method: "POST" }),
	getGoalRollup: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/rollup`),
	compareGoals: (goalId: string, otherGoalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/compare/${encodeURIComponent(otherGoalId)}`),
	exportGoals: (projectId?: string, includeArchived = false) => request<JsonObject>(`/goals/export?include_archived=${includeArchived}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}`),
	getGoalDependencies: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/dependencies`),
	addGoalDependency: (goalId: string, dependency_goal_id: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/dependencies`, json("POST", { dependency_goal_id })),
	removeGoalDependency: (goalId: string, dependency_goal_id: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/dependencies?dependency_goal_id=${encodeURIComponent(dependency_goal_id)}`, { method: "DELETE" }),
	addGoalBlocker: (goalId: string, blocker: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/blockers`, json("POST", { blocker })),
	removeGoalBlocker: (goalId: string, blocker: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/blockers?blocker=${encodeURIComponent(blocker)}`, { method: "DELETE" }),
	getGoalHistory: (goalId: string) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/history`),
	generateGoalPlan: (goalId: string, category: "business" | "operations" = "operations", sessionId?: string) =>
		request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/plan?category=${category}${sessionId ? `&session_id=${encodeURIComponent(sessionId)}` : ""}`, { method: "POST" }),
	updateGoal: (goalId: string, updates: JsonObject) =>
		request<JsonObject>(`/goals/${encodeURIComponent(goalId)}`, json("PATCH", updates)),
	workflowSummary: (projectId?: string, category?: "business" | "operations") => request<JsonObject>(`/workflows/summary${projectId || category ? `?${new URLSearchParams({ ...(projectId ? { project_id: projectId } : {}), ...(category ? { category } : {}) }).toString()}` : ""}`),
	workflowAttention: (projectId?: string, limit = 20) => request<JsonObject>(`/workflows/attention?limit=${limit}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}`),
	workflowTimeline: (days = 30, projectId?: string, limit = 100) => request<JsonObject>(`/workflows/timeline?days=${days}&limit=${limit}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}`),
	searchWorkflows: (query: string, filters: { project_id?: string; status?: string; category?: "business" | "operations"; limit?: number } = {}) => { const params = new URLSearchParams({ q: query }); for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value)); return request<JsonObject>(`/workflows/search?${params.toString()}`); },
	exportWorkflows: (projectId?: string, status?: string, limit = 100) => request<JsonObject>(`/workflows/export?limit=${limit}${projectId ? `&project_id=${encodeURIComponent(projectId)}` : ""}${status ? `&status=${encodeURIComponent(status)}` : ""}`),
	workflowDependencyGraph: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/dependency-graph`),
	workflowHealth: (workflowId: string, staleDays = 7) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/health?stale_days=${staleDays}`),
	workflowReadyTasks: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/ready-tasks`),
	workflowTaskResults: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/task-results`),
	workflowMetricsByProject: () => request<JsonObject>("/workflows/metrics/by-project"),
	blockWorkflowTask: (workflowId: string, taskId: string, reason: string, result?: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/block`, json("POST", { reason, ...(result ? { result } : {}) })),
	failWorkflowTask: (workflowId: string, taskId: string, reason: string, result?: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/fail`, json("POST", { reason, ...(result ? { result } : {}) })),
	retryWorkflowTask: (workflowId: string, taskId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/retry`, { method: "POST" }),
	unblockWorkflowTask: (workflowId: string, taskId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/unblock`, { method: "POST" }),
	startWorkflowTask: (workflowId: string, taskId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/start`, { method: "POST" }),
	completeWorkflowTask: (workflowId: string, taskId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/complete`, { method: "POST" }),
	listWorkflows: (category?: "business" | "operations", filters: { session_id?: string; project_id?: string; goal_id?: string; status?: string; limit?: number } = {}) => {
		const query = new URLSearchParams();
		if (category) query.set("category", category);
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") query.set(key, String(value));
		return request<JsonObject>(`/workflows${query.size ? `?${query.toString()}` : ""}`);
	},
	createWorkflow: (input: { category: "business" | "operations"; title: string; request: string; tasks: string[]; goal_id?: string; project_id?: string; session_id?: string }) =>
		request<JsonObject>("/workflows", json("POST", input)),
	runReadyWorkflow: (workflowId: string, max_tasks = 1, stop_on_failure = true, agent_mode: "auto" | "planner_agent" | "research_agent" | "code_agent" = "auto") =>
		request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/run-ready`, json("POST", { max_tasks, stop_on_failure, agent_mode })),
	previewWorkflowExecution: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/execution-preview`),
	retryFailedWorkflowTasks: (workflowId: string, max_tasks = 20) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/retry-failed`, json("POST", { max_tasks })),
	runGoalReadyWorkflows: (goalId: string, max_tasks = 3) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/run-ready`, json("POST", { max_tasks })),
	listGoalDeliverables: (goalId: string, includeArchived = false) => request<JsonObject>(`/goals/${encodeURIComponent(goalId)}/deliverables${includeArchived ? "?include_archived=true" : ""}`),
	getWorkflow: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}`),
	getWorkflowProgress: (workflowId: string) => request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/progress`),
	getWorkflowTaskHistory: (workflowId: string, taskId: string) =>
		request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/history`),
	getWorkflowTaskResult: (workflowId: string, taskId: string) =>
		request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}/result`),
	listWorkflowDeliverables: (workflowId: string, includeArchived = false) =>
		request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/deliverables${includeArchived ? "?include_archived=true" : ""}`),
	updateWorkflowTask: (workflowId: string, taskId: string, body: JsonObject) =>
		request<JsonObject>(`/workflows/${encodeURIComponent(workflowId)}/tasks/${encodeURIComponent(taskId)}`, json("PATCH", body)),
	listDeviceMessages: (limit = 50) => request<JsonObject>(`/devices/messages?limit=${Math.min(200, Math.max(0, Math.floor(limit)))}`),
	listDevices: (filters: { status?: string; device_type?: string; limit?: number } = {}) => {
		const query = new URLSearchParams();
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") query.set(key, String(value));
		return request<JsonObject>(`/devices${query.size ? `?${query.toString()}` : ""}`);
	},
	registerDevice: (input: { device_id: string; device_type: string; capabilities: string[]; permissions: string[]; connection: string }) =>
		request<JsonObject>("/devices/register", json("POST", input)),
	updateDeviceStatus: (deviceId: string, status: string) =>
		request<JsonObject>(`/devices/${encodeURIComponent(deviceId)}/status`, json("PATCH", { status })),
	search: (query: string) => request<JsonObject>(`/search?q=${encodeURIComponent(query)}`),
	getRelevantMemory: (query: string, sessionId?: string) =>
		request<JsonObject>(`/memory/relevant?q=${encodeURIComponent(query)}${sessionId ? `&session_id=${encodeURIComponent(sessionId)}` : ""}`),
	createMemoryDecision: (input: { decision: string; reason?: string; session_id?: string; project_id?: string; goal_id?: string; alternatives?: string[]; constraints?: string[]; confidence?: number }) =>
		request<JsonObject>("/memory/decisions", json("POST", input)),
	listMemoryDecisions: (filters: { project_id?: string; goal_id?: string; session_id?: string; limit?: number } = {}) => {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value));
		return request<JsonObject>(`/memory/decisions${params.size ? `?${params.toString()}` : ""}`);
	},
	searchMemory: (query: string, filters: { project_id?: string; goal_id?: string; limit?: number } = {}) => {
		const params = new URLSearchParams({ q: query });
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, String(value));
		return request<JsonObject>(`/memory/search?${params.toString()}`);
	},
	summarizeMemory: (filters: { project_id?: string; goal_id?: string } = {}) => {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== "") params.set(key, value);
		return request<JsonObject>(`/memory/summary${params.size ? `?${params.toString()}` : ""}`);
	},
	linkMemory: (source_id: string, target_id: string, relation: string) =>
		request<JsonObject>("/memory/link", json("POST", { source_id, target_id, relation })),
	archiveMemory: (collection: string, record_id: string) =>
		request<JsonObject>("/memory/archive", json("POST", { collection, record_id })),
	evolveMemory: (input: { collection: string; record_id: string; correction: Record<string, string>; reason?: string }) =>
		request<JsonObject>("/memory/evolve", json("POST", input)),
	getOpenApi: () => request<JsonObject>("/openapi.json"),
	listRuns: () => request<JsonObject>("/runs"),
	getRun: (runId: string) => request<JsonObject>(`/runs/${encodeURIComponent(runId)}`),
	resumeRun: (runId: string) => request<JsonObject>(`/runs/${encodeURIComponent(runId)}/resume`, { method: "POST" }),
	uploadVoice: async (file: File) => {
		const form = new FormData();
		form.append("audio", file);
		return request<JsonObject>("/voice/upload", { method: "POST", body: form });
	},
	listMicrophoneDevices: () => request<JsonObject>("/voice/microphone/devices"),
	recordMicrophone: (duration_seconds = 5, device_index?: number, session_id?: string) =>
		request<JsonObject>("/voice/microphone/record", json("POST", {
			duration_seconds,
			...(device_index !== undefined ? { device_index } : {}),
			...(session_id ? { session_id } : {}),
		})),
	processVoiceCapture: (audio_artifact_id: string, generate_summary = true) =>
		request<JsonObject>("/voice/process", json("POST", { audio_artifact_id, generate_summary })),
	activateVoiceFromArtifact: (artifact_id: string) => request<JsonObject>("/voice/activation", json("POST", { artifact_id })),
	playVoiceText: (text: string, language: "en" | "ta" | "ta-en" = "en") =>
		request<JsonObject>("/voice/playback", json("POST", { text, language })),
	retryVoiceSummary: (transcript_artifact_id: string) =>
		request<JsonObject>("/voice/retry-summary", json("POST", { transcript_artifact_id })),
	transcribeVoice: (artifact_id: string) => request<JsonObject>("/voice/transcript", json("POST", { artifact_id })),
	summarizeVoice: (artifact_id: string) => request<JsonObject>("/voice/summary", json("POST", { artifact_id })),
	saveVoiceResult: (sessionId: string, audio_artifact_id: string, transcript_artifact_id?: string, summary_artifact_id?: string) =>
		request<JsonObject>(`/sessions/${encodeURIComponent(sessionId)}/voice-result`, json("POST", { audio_artifact_id, ...(transcript_artifact_id ? { transcript_artifact_id } : {}), ...(summary_artifact_id ? { summary_artifact_id } : {}) })),
	getWakeWordStatus: () => request<JsonObject>("/voice/wake-word/status"),
	startWakeWord: () => request<JsonObject>("/voice/wake-word/start", { method: "POST" }),
	stopWakeWord: () => request<JsonObject>("/voice/wake-word/stop", { method: "POST" }),
	marketWatchlist: () => request<JsonObject>("/market/watchlist"),
	marketAddWatchlist: (input: {symbol:string;exchange:string}) => request<JsonObject>("/market/watchlist", json("POST", input)),
	marketRemoveWatchlist: (symbol:string, exchange="NSE") => request<JsonObject>(`/market/watchlist/${encodeURIComponent(symbol)}?exchange=${encodeURIComponent(exchange)}`, {method:"DELETE"}),
	marketPortfolio: () => request<JsonObject>("/market/portfolio"),
	marketAddHolding: (input: {symbol:string;exchange:string;quantity:number;average_price:number}) => request<JsonObject>("/market/portfolio/holdings", json("POST", input)),
	marketImport: (input: {symbol:string;exchange:string;candles:unknown[]}) => request<JsonObject>("/market/history/import", json("POST", input)),
	marketFetchHistory: (symbol:string, exchange="NSE", period="1y", interval="1d") => request<JsonObject>(`/market/history/fetch/${encodeURIComponent(symbol)}?exchange=${encodeURIComponent(exchange)}&period=${period}&interval=${interval}`, {method:"POST"}),
	marketAnalyze: (symbol:string, exchange="NSE") => request<JsonObject>(`/market/analysis/${encodeURIComponent(symbol)}?exchange=${encodeURIComponent(exchange)}`),
	marketPatterns: (symbol:string, exchange="NSE") => request<JsonObject>(`/market/patterns/${encodeURIComponent(symbol)}?exchange=${encodeURIComponent(exchange)}`),
	marketBacktest: (input: JsonObject) => request<JsonObject>("/market/backtest/sma-crossover", json("POST", input)),
	marketScan: () => request<JsonObject>("/market/scanner/watchlist"),
	marketSaveFundamentals: (input: JsonObject) => request<JsonObject>("/market/fundamentals/import", json("POST", input)),
	marketFundamentals: (symbol:string, exchange="NSE") => request<JsonObject>(`/market/fundamentals/${encodeURIComponent(symbol)}?exchange=${encodeURIComponent(exchange)}`),
	marketComparePeers: (input: JsonObject) => request<JsonObject>("/market/fundamentals/peers", json("POST", input)),
	marketPositionRisk: (input: JsonObject) => request<JsonObject>("/market/risk/position-size", json("POST", input)),
	marketPaperPortfolio: () => request<JsonObject>("/market/paper/portfolio"),
	marketPaperTrades: () => request<JsonObject>("/market/paper/trades"),
	marketPaperTrade: (input: JsonObject) => request<JsonObject>("/market/paper/trades", json("POST", input)),
	creatorCreate: (input: JsonObject) => request<JsonObject>("/creator/create", json("POST", input)),
	creatorAudio: (input: JsonObject) => request<JsonObject>("/creator/audio", json("POST", input)),
	localSound: (style: string, duration_seconds: number) => request<JsonObject>("/creator/local-sound", json("POST", {style,duration_seconds})),
	localMusic: (style: string, tempo: number, repeats: number) => request<JsonObject>("/creator/local-music", json("POST", {style,tempo,repeats})),
	localModel: (shape: string, size: number) => request<JsonObject>("/creator/local-model", json("POST", {shape,size})),
	projectTextExport: (project: string, version: string) => request<JsonObject>(`/projects/${encodeURIComponent(project)}/${encodeURIComponent(version)}/export-text`, {method:"POST"}),
	creatorVideo: (input: JsonObject) => request<JsonObject>("/creator/video", json("POST", input)),
	localBuildInfo: () => request<JsonObject>("/local-build-info"),
	businessMethods: () => request<JsonObject>("/business/methods"),
	businessEvaluate: (input: JsonObject) => request<JsonObject>("/business/evaluate", json("POST", input)),
	businessGenerate: (input: JsonObject) => request<JsonObject>("/business/projects", json("POST", input)),
	businessProjects: () => request<JsonObject>("/business/projects"),
	businessProject: (projectId: string) => request<JsonObject>(`/business/projects/${encodeURIComponent(projectId)}`),
	businessApprove: (projectId: string, input: JsonObject) => request<JsonObject>(`/business/projects/${encodeURIComponent(projectId)}/approve`, json("POST", input)),
	businessExport: (projectId: string) => request<JsonObject>(`/business/projects/${encodeURIComponent(projectId)}/export`, json("POST", {})),
	generateImage: (prompt:string, image_type:"image"|"diagram"|"blueprint"|"schematic"="image") => request<JsonObject>("/images/generate", json("POST", {prompt,image_type})),
	deviceEcosystemOverview: () => request<JsonObject>("/devices/ecosystem/overview"),
	deviceEcosystemPlan: (deviceId:string, capability:string) => request<JsonObject>(`/devices/ecosystem/plan/${encodeURIComponent(deviceId)}?capability=${encodeURIComponent(capability)}`),
	registerDeviceProfile: (input: JsonObject) => request<JsonObject>("/device-profiles", json("POST", input)),
	sendDeviceCommand: (deviceId:string, input: JsonObject) => request<JsonObject>(`/devices/${encodeURIComponent(deviceId)}/commands`, json("POST", input)),
	deviceDiscover: () => request<JsonObject>("/devices/discover"),
	deviceEstopStatus: () => request<JsonObject>("/devices/estop"),
	deviceEstopEngage: (reason:string) => request<JsonObject>("/devices/estop", json("POST", {confirmed:true, reason})),
	deviceEstopRelease: () => request<JsonObject>("/devices/estop/release", json("POST", {confirmed:true})),
	deviceCommandAudit: (limit=50) => request<JsonObject>(`/devices/commands/audit?limit=${Math.min(200,Math.max(0,limit))}`),
	deviceSimulationStatus: () => request<JsonObject>("/devices/simulation"),
	deviceSimulationCreate: (deviceId:string, deviceType:string) => request<JsonObject>("/devices/simulation/devices", json("POST", {device_id:deviceId, device_type:deviceType})),
	deviceSimulationMessage: (deviceId:string, deviceType:string, messageType:string, payload:JsonObject={}) => request<JsonObject>("/devices/simulation/messages", json("POST", {device_id:deviceId, device_type:deviceType, message_type:messageType, payload})),
};
