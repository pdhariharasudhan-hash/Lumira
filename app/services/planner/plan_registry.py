class PlanRegistry:

    def __init__(self):

        self.plans = {

            "build_api": [
                "validate",
                "builder",
                "execute",
                "code",
                "save_project"
            ],

            "generate_image": [
                "generate_image",
                "save_artifact"
            ],

            "voice_capture": [
                "capture_audio",
                "save_artifact",
                "transcribe",
                "summarize"
            ],

            "document_generation": [
                "validate_document_request", "generate_document_outline", "save_artifact"
            ],
            "video_generation": [
                "validate_video_request", "authorize_provider", "generate_video", "validate_media", "save_artifact"
            ],
            "local_sound_artifact": ["validate_bounded_sound_parameters", "render_local_wave", "save_artifact"],
            "local_music_artifact": ["validate_bounded_melody_parameters", "render_original_notes", "save_artifact"],
            "local_geometry_artifact": ["validate_educational_solid", "generate_mesh", "save_artifact"],
            "local_project_export": ["validate_selected_project_version", "select_eligible_text_files", "save_zip_artifact"],
            "local_voice_turn": ["validate_session_and_artifact_lineage", "save_voice_turn"],
            "local_speech_artifact": ["validate_speech_request", "authorize_provider", "synthesize_audio", "save_artifact"],
            "technical_research": ["validate_research_request", "authorize_provider", "retrieve_sources", "validate_evidence"],
            "knowledge_retrieval": ["validate_research_request", "retrieve_saved_knowledge", "validate_evidence"],
            "comparison": ["validate_research_request", "retrieve_sources", "compare_evidence"],
            "image_analysis": ["validate_image_request", "authorize_provider", "analyze_image"],
            "image_artifact_analysis": ["validate_artifact_request", "authorize_provider", "analyze_image"],
            "plugin_execution": ["validate_plugin_policy", "authorize_plugin_permissions", "execute_plugin_sandbox"],
            "search": [
                "search"
            ]
        }

    def get_plan(
        self,
        plan_name: str
    ):
        """Return an isolated copy so callers cannot mutate registered plans."""
        if not isinstance(plan_name, str):
            return None
        plan = self.plans.get(plan_name)
        return list(plan) if isinstance(plan, list) else None

    def list_plans(
        self
    ):

        return list(
            self.plans.keys()
        )