import type { CookingState, ProcessingStatus, ProvenanceLabel } from "../types";

export function formatTimestamp(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds) || seconds < 0) {
    return "No timestamp";
  }
  const total = Math.floor(seconds);
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return "—";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const PROVENANCE_META: Record<
  ProvenanceLabel,
  { label: string; shortLabel: string; description: string; classes: string }
> = {
  said_by_cook: {
    label: "Said by the cook",
    shortLabel: "Said by cook",
    description: "Explicitly stated by the cook in the video audio or transcript.",
    classes: "bg-forest-soft text-forest border border-forest/20",
  },
  seen_in_video: {
    label: "Seen in the video",
    shortLabel: "Seen in video",
    description: "Visually observed in extracted video frames, not explicitly spoken.",
    classes: "bg-terracotta-soft text-terracotta-dark border border-terracotta/25",
  },
  ai_suggestion: {
    label: "AI suggestion",
    shortLabel: "AI suggestion",
    description: "Added to help beginners — not confirmed by the original cook.",
    classes: "bg-turmeric-soft text-[#7E570E] border border-dashed border-turmeric/60",
  },
  uncertain: {
    label: "Not specified / uncertain",
    shortLabel: "Uncertain",
    description: "The video does not provide enough evidence to confirm this detail.",
    classes: "bg-parchment text-ink-muted border border-line",
  },
};

export const STATUS_META: Record<
  ProcessingStatus,
  { label: string; classes: string }
> = {
  uploading: { label: "Uploading", classes: "bg-turmeric-soft text-[#7E570E] border-turmeric/30" },
  queued: { label: "Queued", classes: "bg-parchment text-ink-muted border-line" },
  processing_video: { label: "Processing video", classes: "bg-turmeric-soft text-[#7E570E] border-turmeric/30" },
  extracting_steps: { label: "Extracting steps", classes: "bg-terracotta-soft text-terracotta-dark border-terracotta/30" },
  generating_recipe: { label: "Generating recipe", classes: "bg-forest-soft text-forest border-forest/25" },
  ready: { label: "Ready", classes: "bg-forest-soft text-forest border-forest/25" },
  failed: { label: "Failed", classes: "bg-red-50 text-red-700 border-red-200" },
};

export const COOKING_STATE_META: Record<
  CookingState,
  { label: string; classes: string; description: string }
> = {
  not_started: {
    label: "Not started",
    classes: "bg-parchment text-ink-muted border-line",
    description: "Begin this step when you're ready.",
  },
  in_progress: {
    label: "In progress",
    classes: "bg-turmeric-soft text-[#7E570E] border-turmeric/30",
    description: "Keep cooking and check in anytime.",
  },
  needs_attention: {
    label: "Needs attention",
    classes: "bg-red-50 text-red-700 border-red-200",
    description: "Slow down or check heat/moisture before continuing.",
  },
  ready_for_next_step: {
    label: "Ready for next step",
    classes: "bg-forest-soft text-forest border-forest/30",
    description: "Repeated checks look ready — confirm when you agree.",
  },
  completed: {
    label: "Completed",
    classes: "bg-forest text-white border-forest",
    description: "Dish finished. Enjoy your meal!",
  },
};
