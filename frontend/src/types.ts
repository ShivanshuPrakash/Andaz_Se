export type ProvenanceLabel =
  | "said_by_cook"
  | "seen_in_video"
  | "ai_suggestion"
  | "uncertain";

export type ProcessingStatus =
  | "uploading"
  | "queued"
  | "processing_video"
  | "extracting_steps"
  | "generating_recipe"
  | "ready"
  | "failed";

export type ConfidenceLevel = "high" | "medium" | "low" | "unknown";

export type CookingState =
  | "not_started"
  | "in_progress"
  | "needs_attention"
  | "ready_for_next_step"
  | "completed";

export interface TimeEstimate {
  minutes?: number | null;
  display?: string | null;
  provenance: ProvenanceLabel;
  note?: string | null;
}

export interface BeginnerSuggestion {
  text: string;
  estimated_quantity?: number | null;
  estimated_unit?: string | null;
  rationale?: string | null;
  label: string;
}

export interface IngredientAction {
  step_number: number;
  original_spoken_description: string;
  audio_timestamp_sec?: number | null;
  visual_timestamp_sec?: number | null;
  action_frame_key?: string | null;
  action_frame_url?: string | null;
  action_frame_timestamp_sec?: number | null;
  visual_observation?: string | null;
  visual_quantity_assessment?: "estimated" | "range" | "not_measurable";
  visual_quantity_estimate?: number | null;
  visual_quantity_range_min?: number | null;
  visual_quantity_range_max?: number | null;
  visual_quantity_unit?: string | null;
  visual_quantity_confidence?: ConfidenceLevel;
  visual_quantity_uncertainty?: string | null;
}

export interface Ingredient {
  ingredient_id: string;
  name: string;
  original_quantity?: number | null;
  unit?: string | null;
  original_spoken_description: string;
  provenance: ProvenanceLabel;
  confidence: ConfidenceLevel;
  is_scalable: boolean;
  uncertainty_note?: string | null;
  beginner_suggestion?: BeginnerSuggestion | null;
  category?: string | null;
  step_number?: number | null;
  audio_timestamp_sec?: number | null;
  visual_timestamp_sec?: number | null;
  action_frame_key?: string | null;
  action_frame_url?: string | null;
  action_frame_timestamp_sec?: number | null;
  visual_observation?: string | null;
  visual_quantity_assessment?: "estimated" | "range" | "not_measurable";
  visual_quantity_estimate?: number | null;
  visual_quantity_range_min?: number | null;
  visual_quantity_range_max?: number | null;
  visual_quantity_unit?: string | null;
  visual_quantity_confidence?: ConfidenceLevel;
  visual_quantity_uncertainty?: string | null;
  actions: IngredientAction[];
}

export interface VisualCue {
  description: string;
  provenance: ProvenanceLabel;
  confidence: ConfidenceLevel;
}

export interface RecoveryTip {
  issue: string;
  suggestion: string;
  provenance: ProvenanceLabel;
  safety_note?: string | null;
}

export interface GlossaryTerm {
  term: string;
  explanation: string;
  provenance: ProvenanceLabel;
}

export interface RecipeStep {
  step_number: number;
  title: string;
  original_instruction: string;
  beginner_instruction?: string | null;
  start_timestamp_sec?: number | null;
  end_timestamp_sec?: number | null;
  frame_key?: string | null;
  frame_url?: string | null;
  frame_timestamp_sec?: number | null;
  visual_observations: string[];
  visual_cues: VisualCue[];
  expected_stage_description?: string | null;
  provenance: ProvenanceLabel;
  confidence: ConfidenceLevel;
  uncertainty_note?: string | null;
  beginner_tips: string[];
  common_mistakes: string[];
  recovery_guidance: RecoveryTip[];
  key_terms: GlossaryTerm[];
  duration_note?: string | null;
}

export interface SourceVideoInfo {
  object_key: string;
  original_filename: string;
  content_type: string;
  size_bytes?: number | null;
  duration_seconds?: number | null;
  width?: number | null;
  height?: number | null;
  has_audio?: boolean | null;
  frame_count_extracted: number;
  video_url?: string | null;
}

export interface Recipe {
  recipe_id: string;
  title: string;
  description: string;
  beginner_overview?: string | null;
  language: string;
  original_servings?: number | null;
  servings_provenance: ProvenanceLabel;
  preparation_time: TimeEstimate;
  cooking_time: TimeEstimate;
  cover_frame_key?: string | null;
  cover_frame_url?: string | null;
  ingredients: Ingredient[];
  steps: RecipeStep[];
  source_video?: SourceVideoInfo | null;
  transcript_summary?: string | null;
  transcript_reliability: ConfidenceLevel;
  overall_uncertainties: string[];
  general_beginner_notes: string[];
  created_at: string;
  updated_at: string;
  processing_status: ProcessingStatus;
  processing_stage_message?: string | null;
  processing_progress: number;
  error_message?: string | null;
  is_sample: boolean;
  ai_models_used: Record<string, string>;
}

export interface RecipeListItem {
  recipe_id: string;
  title: string;
  description: string;
  language: string;
  original_servings?: number | null;
  cover_frame_url?: string | null;
  step_count: number;
  ingredient_count: number;
  processing_status: ProcessingStatus;
  processing_stage_message?: string | null;
  processing_progress: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  is_sample: boolean;
}

export interface StatusResponse {
  recipe_id: string;
  processing_status: ProcessingStatus;
  processing_stage_message?: string | null;
  processing_progress: number;
  error_message?: string | null;
  updated_at: string;
  can_retry: boolean;
  source_video_key?: string | null;
}

export interface PresignUploadResponse {
  recipe_id: string;
  object_key: string;
  upload_url: string;
  method: "PUT";
  headers: Record<string, string>;
  expires_in_seconds: number;
  storage_backend: "local" | "s3";
}

export interface CookingVisualAnalysis {
  cooking_area_visible: boolean;
  stage_can_be_assessed: boolean;
  detected_observations: string[];
  matches_expected_step?: boolean | null;
  assessment: "undercooked" | "on_track" | "ready" | "overcooked" | "uncertain";
  recommended_next_action: string;
  confidence: ConfidenceLevel;
  needs_another_image: boolean;
  camera_adjustment_hint?: string | null;
  recovery_suggestion?: string | null;
  safety_note?: string | null;
}

export interface CookingCheckResponse {
  recipe_id: string;
  step_number: number;
  analysis: CookingVisualAnalysis;
  suggested_state: CookingState;
  consecutive_ready_count: number;
  advance_recommendation: "stay" | "confirm_before_advancing" | "address_issue";
  requires_user_confirmation: boolean;
  model_used: string;
}

export interface CookingFeedbackResponse {
  recipe_id: string;
  step_number: number;
  guidance: string;
  likely_issue?: string | null;
  suggested_actions: string[];
  safety_note?: string | null;
  source: "gemini" | "rule_based_guide";
  model_used?: string | null;
}

export interface HealthResponse {
  status: string;
  app: string;
  storage_backend: string;
  repository_backend: string;
  gemini_configured: boolean;
  ffmpeg_available: boolean;
  models: Record<string, string>;
}
