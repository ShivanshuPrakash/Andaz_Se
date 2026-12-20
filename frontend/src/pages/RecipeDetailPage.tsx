import React, { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Camera,
  CheckCircle2,
  Clock,
  Eye,
  HelpCircle,
  Lightbulb,
  Loader2,
  Minus,
  Plus,
  ShieldAlert,
  Sparkles,
  Users,
  ZoomIn,
} from "lucide-react";
import { FrameLightbox } from "../components/FrameLightbox";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { SampleBanner } from "../components/SampleBanner";
import { RecipeVisualFallback } from "../components/RecipeVisualFallback";
import { STOCK_CULINARY_IMAGES } from "../lib/stockImages";
import { fetchRecipe } from "../lib/api";
import { formatTimestamp } from "../lib/format";
import { formatQuantity, scaleIngredients } from "../lib/scaling";
import type { Ingredient, IngredientAction, Recipe } from "../types";

function getIngredientActionItems(
  ingredients: Ingredient[]
): Array<{ ingredient: Ingredient; action: IngredientAction }> {
  return ingredients.flatMap((ingredient) => {
    if (ingredient.actions?.length) {
      return ingredient.actions.map((action) => ({ ingredient, action }));
    }
    if (!ingredient.action_frame_url) return [];
    return [
      {
        ingredient,
        action: {
          step_number: ingredient.step_number || 0,
          original_spoken_description: ingredient.original_spoken_description,
          audio_timestamp_sec: ingredient.audio_timestamp_sec,
          visual_timestamp_sec: ingredient.visual_timestamp_sec,
          action_frame_key: ingredient.action_frame_key,
          action_frame_url: ingredient.action_frame_url,
          action_frame_timestamp_sec: ingredient.action_frame_timestamp_sec,
          visual_observation: ingredient.visual_observation,
          visual_quantity_assessment: ingredient.visual_quantity_assessment,
          visual_quantity_estimate: ingredient.visual_quantity_estimate,
          visual_quantity_range_min: ingredient.visual_quantity_range_min,
          visual_quantity_range_max: ingredient.visual_quantity_range_max,
          visual_quantity_unit: ingredient.visual_quantity_unit,
          visual_quantity_confidence: ingredient.visual_quantity_confidence,
          visual_quantity_uncertainty: ingredient.visual_quantity_uncertainty,
        },
      },
    ];
  });
}

export const RecipeDetailPage: React.FC = () => {
  const { recipeId } = useParams<{ recipeId: string }>();
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [checkedIds, setCheckedIds] = useState<Set<string>>(new Set());
  const [servings, setServings] = useState<number>(4);
  const [showAiSuggestions, setShowAiSuggestions] = useState(true);
  const [lightbox, setLightbox] = useState<{
    url: string;
    caption: string;
    ts?: number | null;
  } | null>(null);

  useEffect(() => {
    if (!recipeId) return;
    setLoading(true);
    setError(null);
    fetchRecipe(recipeId)
      .then((data) => {
        setRecipe(data);
        setServings(data.original_servings || 4);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load recipe."))
      .finally(() => setLoading(false));
  }, [recipeId]);

  const scaledIngredients = useMemo(() => {
    if (!recipe) return [];
    return scaleIngredients(recipe.ingredients, recipe.original_servings, servings);
  }, [recipe, servings]);

  const toggleIngredient = (id: string) => {
    setCheckedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  if (loading) {
    return (
      <div className="py-24 flex flex-col items-center gap-3 text-ink-muted">
        <Loader2 className="w-7 h-7 animate-spin text-forest" />
        <p className="text-sm">Opening recipe book...</p>
      </div>
    );
  }

  if (error || !recipe) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center space-y-4">
        <p className="text-red-700 font-semibold">{error || "Recipe not found."}</p>
        <Link to="/recipes" className="btn-secondary">
          <ArrowLeft className="w-4 h-4" /> Back to Recipe Library
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-10 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/recipes"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-forest transition-colors"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Recipe Library
        </Link>
        {recipe.processing_status !== "ready" && (
          <Link to={`/recipes/${recipe.recipe_id}/processing`} className="btn-secondary py-1.5 px-3 text-xs">
            View Processing Status
          </Link>
        )}
      </div>

      {recipe.is_sample && <SampleBanner />}

      {/* Recipe Hero Card */}
      <section className="overflow-hidden rounded-[2rem] border border-line/80 bg-card shadow-soft grid lg:grid-cols-12">
        <div className="lg:col-span-5 relative min-h-[18rem] bg-parchment">
          <RecipeVisualFallback
            title={recipe.title}
            caption="Stock culinary image"
            imageUrl={STOCK_CULINARY_IMAGES[recipe.recipe_id.length % STOCK_CULINARY_IMAGES.length]}
          />
        </div>

        <div className="lg:col-span-7 p-6 sm:p-9 lg:p-10 flex flex-col justify-between gap-7">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full bg-parchment border border-line text-xs font-semibold text-ink-muted">
                {recipe.language}
              </span>
              {recipe.source_video?.duration_seconds && (
                <span className="px-2.5 py-0.5 rounded-full bg-forest-soft text-forest text-xs font-semibold">
                  Source video: {formatTimestamp(recipe.source_video.duration_seconds)}
                </span>
              )}
              {recipe.source_video?.frame_count_extracted ? (
                <span className="px-2.5 py-0.5 rounded-full bg-terracotta-soft text-terracotta-dark text-xs font-semibold">
                  {recipe.source_video.frame_count_extracted} frames extracted
                </span>
              ) : null}
            </div>
            <h1 className="font-display text-4xl sm:text-5xl font-semibold text-ink leading-[1.02] tracking-[-0.025em]">
              {recipe.title}
            </h1>
            <p className="text-sm sm:text-base text-ink-muted leading-relaxed">
              {recipe.description}
            </p>
            {recipe.beginner_overview && (
              <div className="rounded-xl bg-parchment/55 border border-line p-4 text-xs text-ink leading-relaxed">
                <span className="inline-flex items-center gap-1 font-semibold text-forest mb-1">
                  <Sparkles className="w-3.5 h-3.5" /> Beginner overview (AI summary)
                </span>
                <p>{recipe.beginner_overview}</p>
              </div>
            )}
          </div>

          {/* Metadata Strip */}
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl bg-cream border border-line/70 p-3.5 space-y-1">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted flex items-center gap-1">
                  <Clock className="w-3 h-3" /> Prep
                </p>
                <p className="text-sm font-bold text-ink">
                  {recipe.preparation_time.display || "Not specified"}
                </p>
                <ProvenanceBadge provenance={recipe.preparation_time.provenance} short />
              </div>

              <div className="rounded-xl bg-cream border border-line/70 p-3.5 space-y-1">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted flex items-center gap-1">
                  <Clock className="w-3 h-3" /> Cook
                </p>
                <p className="text-sm font-bold text-ink">
                  {recipe.cooking_time.display || "Not specified"}
                </p>
                <ProvenanceBadge provenance={recipe.cooking_time.provenance} short />
              </div>

              <div className="rounded-xl bg-cream border border-line/70 p-3.5 space-y-1">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted flex items-center gap-1">
                  <Users className="w-3 h-3" /> Serves
                </p>
                <p className="text-sm font-bold text-ink">
                  {recipe.original_servings ?? "Unknown"}
                </p>
                <ProvenanceBadge provenance={recipe.servings_provenance} short />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Link to={`/recipes/${recipe.recipe_id}/cook`} className="btn-accent py-3 px-6">
                <Camera className="w-4 h-4" />
                Start Cooking (Live Assistant)
              </Link>
              <a href="#steps" className="btn-secondary py-3 px-5">
                <BookOpen className="w-4 h-4" />
                Jump to Steps
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Main Layout: Ingredients sidebar + Step-by-step recipe book */}
      <div className="grid lg:grid-cols-12 gap-8 items-start">
        {/* Ingredients column */}
        <aside className="lg:col-span-4 lg:sticky lg:top-20 space-y-5">
          <div className="quiet-panel p-5 sm:p-6 space-y-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-2xl font-bold text-ink">Ingredients</h2>
              <span className="text-xs font-semibold text-ink-muted">
                {checkedIds.size}/{recipe.ingredients.length} ready
              </span>
            </div>

            {/* Deterministic Serving Adjuster */}
            <div className="rounded-xl bg-parchment/65 p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-ink">Adjust servings</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setServings((s) => Math.max(1, s - 1))}
                    className="w-7 h-7 rounded-lg bg-card border border-line flex items-center justify-center hover:bg-parchment"
                    aria-label="Decrease servings"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <span className="w-6 text-center text-sm font-bold text-ink">{servings}</span>
                  <button
                    type="button"
                    onClick={() => setServings((s) => Math.min(24, s + 1))}
                    className="w-7 h-7 rounded-lg bg-card border border-line flex items-center justify-center hover:bg-parchment"
                    aria-label="Increase servings"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <p className="text-[11px] text-ink-muted leading-snug">
                {recipe.original_servings
                  ? "Only exact numeric quantities are scaled. Qualitative phrases (“to taste”, “a pinch”) are preserved as-is."
                  : "Original serving count is unknown, so numeric quantities are shown as recorded without scaling."}
              </p>
            </div>

            <label className="flex items-center gap-2 text-xs text-ink-muted cursor-pointer select-none">
              <input
                type="checkbox"
                checked={showAiSuggestions}
                onChange={(e) => setShowAiSuggestions(e.target.checked)}
                className="rounded border-line text-forest focus:ring-forest"
              />
              Show separate AI beginner quantity estimates
            </label>

            <ul className="divide-y divide-line/60">
              {scaledIngredients.map((ing) => {
                const checked = checkedIds.has(ing.ingredient_id);
                return (
                  <li key={ing.ingredient_id} className="py-3 first:pt-1 last:pb-1 space-y-1.5">
                    <button
                      type="button"
                      onClick={() => toggleIngredient(ing.ingredient_id)}
                      className="w-full text-left flex items-start gap-2.5 group"
                    >
                      <span
                        className={`mt-0.5 w-4.5 h-4.5 w-4 h-4 rounded border flex items-center justify-center shrink-0 transition-colors ${
                          checked
                            ? "bg-forest border-forest text-white"
                            : "border-ink-subtle/60 bg-card group-hover:border-forest"
                        }`}
                      >
                        {checked && <CheckCircle2 className="w-3 h-3" />}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-baseline justify-between gap-2">
                          <span
                            className={`text-sm font-semibold ${
                              checked ? "line-through text-ink-muted" : "text-ink"
                            }`}
                          >
                            {ing.name}
                          </span>
                          <span
                            className={`text-xs font-bold shrink-0 ${
                              ing.isScaledNow ? "text-terracotta-dark" : "text-forest"
                            }`}
                          >
                            {ing.scaledDisplay}
                          </span>
                        </div>
                        <p className="text-xs text-ink-muted italic mt-0.5">
                          “{ing.original_spoken_description}”
                        </p>
                      </div>
                    </button>

                    <div className="pl-6 flex flex-wrap items-center gap-1.5">
                      <ProvenanceBadge provenance={ing.provenance} short />
                      {ing.scalingNote && (
                        <span className="text-[10px] text-ink-muted">{ing.scalingNote}</span>
                      )}
                    </div>

                    {showAiSuggestions && ing.beginner_suggestion && (
                      <div className="ml-6 rounded-lg border border-dashed border-turmeric/60 bg-turmeric-soft/65 px-2.5 py-1.5 text-[11px] text-[#6B4A0A]">
                        <span className="font-semibold">AI Suggestion (estimate):</span>{" "}
                        {ing.beginner_suggestion.text}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>

          {recipe.overall_uncertainties.length > 0 && (
            <div className="rounded-2xl border border-line bg-parchment/60 p-4 space-y-2">
              <p className="text-xs font-semibold text-ink inline-flex items-center gap-1.5">
                <HelpCircle className="w-4 h-4 text-ink-muted" />
                Recorded Uncertainties
              </p>
              <ul className="space-y-1.5 text-xs text-ink-muted list-disc pl-4">
                {recipe.overall_uncertainties.map((u, i) => (
                  <li key={i}>{u}</li>
                ))}
              </ul>
            </div>
          )}
        </aside>

        {/* Steps column */}
        <section id="steps" className="lg:col-span-8 space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-ink">
                Step-by-Step Visual Guide
              </h2>
              <p className="text-xs text-ink-muted mt-0.5">
                Original cook’s words are always kept distinct from beginner explanations.
              </p>
            </div>
            <Link to={`/recipes/${recipe.recipe_id}/cook`} className="text-xs font-semibold text-terracotta hover:underline inline-flex items-center gap-1">
              Follow step-by-step in Cooking Mode →
            </Link>
          </div>

          {recipe.steps.map((step) => (
            <article
              key={step.step_number}
              className="overflow-hidden rounded-[1.5rem] border border-line/80 bg-card"
            >
              <div className="p-5 sm:p-7 space-y-5">
                {/* Step header */}
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <span className="w-10 h-10 rounded-full bg-forest text-cream font-display font-semibold text-lg flex items-center justify-center shrink-0">
                      {step.step_number}
                    </span>
                    <div>
                      <h3 className="font-display text-xl sm:text-2xl font-bold text-ink leading-tight">
                        {step.title}
                      </h3>
                      <div className="flex flex-wrap items-center gap-2 mt-1.5">
                        <ProvenanceBadge provenance={step.provenance} short />
                        {(step.start_timestamp_sec !== null && step.start_timestamp_sec !== undefined) ||
                        (step.frame_timestamp_sec !== null && step.frame_timestamp_sec !== undefined) ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-parchment text-ink-muted border border-line">
                            <Clock className="w-3 h-3" />
                            {step.start_timestamp_sec != null
                              ? `${formatTimestamp(step.start_timestamp_sec)}${
                                  step.end_timestamp_sec != null
                                    ? ` – ${formatTimestamp(step.end_timestamp_sec)}`
                                    : ""
                                }`
                              : `Frame @ ${formatTimestamp(step.frame_timestamp_sec)}`}
                          </span>
                        ) : (
                          <span className="text-[11px] text-ink-subtle">No source timestamp</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Actual extracted video frame */}
                {step.frame_url && (
                  <button
                    type="button"
                    onClick={() =>
                      setLightbox({
                        url: step.frame_url!,
                        caption: `Step ${step.step_number}: ${step.title}`,
                        ts: step.frame_timestamp_sec ?? step.start_timestamp_sec,
                      })
                    }
                    className="relative w-full rounded-xl overflow-hidden bg-parchment border border-line group block"
                  >
                    <img
                      src={step.frame_url}
                      alt={`Step ${step.step_number}: ${step.title}`}
                      className="w-full max-h-72 object-cover group-hover:scale-[1.01] transition-transform duration-200"
                    />
                    <span className="absolute bottom-2.5 right-2.5 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-ink/75 text-white text-[11px] font-semibold">
                      <ZoomIn className="w-3 h-3" /> Inspect frame
                    </span>
                    {step.frame_timestamp_sec != null && (
                      <span className="absolute bottom-2.5 left-2.5 px-2.5 py-1 rounded-full bg-ink/75 text-white text-[11px] font-semibold">
                        Video {formatTimestamp(step.frame_timestamp_sec)}
                      </span>
                    )}
                  </button>
                )}

                {/* Exact ingredient-action frames, extracted around the visual timestamp */}
                {getIngredientActionItems(recipe.ingredients)
                  .filter(({ action }) => action.step_number === step.step_number)
                  .map(({ ingredient, action }) => (
                    <div
                      key={`${ingredient.ingredient_id}-${action.audio_timestamp_sec ?? action.visual_timestamp_sec}`}
                      className="rounded-xl border border-forest/20 bg-forest-soft/35 p-4 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-xs font-semibold uppercase tracking-wider text-forest">
                          Exact {ingredient.name} action
                        </p>
                        <ProvenanceBadge provenance={ingredient.provenance} short />
                      </div>
                      <p className="text-sm text-ink italic">
                        “{action.original_spoken_description}”
                      </p>
                      <div className="flex flex-wrap gap-2 text-[11px] text-ink-muted">
                        {action.audio_timestamp_sec != null && (
                          <span className="px-2 py-0.5 rounded-full bg-card border border-line">
                            Audio {formatTimestamp(action.audio_timestamp_sec)}
                          </span>
                        )}
                        {action.visual_timestamp_sec != null && (
                          <span className="px-2 py-0.5 rounded-full bg-card border border-line">
                            Visual {formatTimestamp(action.visual_timestamp_sec)}
                          </span>
                        )}
                        {action.action_frame_timestamp_sec != null && (
                          <span className="px-2 py-0.5 rounded-full bg-card border border-line">
                            Source frame {formatTimestamp(action.action_frame_timestamp_sec)}
                          </span>
                        )}
                      </div>
                      {action.visual_observation && (
                        <p className="text-xs text-ink-muted leading-relaxed">
                          <strong className="text-ink">Visible action:</strong>{" "}
                          {action.visual_observation}
                        </p>
                      )}
                      <p className="text-xs text-ink-muted">
                        <strong className="text-ink">Visual quantity:</strong>{" "}
                        {action.visual_quantity_assessment === "estimated" &&
                        action.visual_quantity_estimate != null
                          ? `~${formatQuantity(action.visual_quantity_estimate)} ${
                              action.visual_quantity_unit || ""
                            }`.trim()
                          : action.visual_quantity_assessment === "range" &&
                            action.visual_quantity_range_min != null &&
                            action.visual_quantity_range_max != null
                          ? `${formatQuantity(action.visual_quantity_range_min)}–${formatQuantity(
                              action.visual_quantity_range_max
                            )} ${action.visual_quantity_unit || ""}`.trim()
                          : "Not measurable from video."}
                        {action.visual_quantity_confidence && (
                          <span className="ml-1">
                            ({action.visual_quantity_confidence} confidence)
                          </span>
                        )}
                      </p>
                      {action.visual_quantity_uncertainty && (
                        <p className="text-[11px] text-ink-muted">
                          {action.visual_quantity_uncertainty}
                        </p>
                      )}
                      {action.action_frame_url ? (
                        <button
                          type="button"
                          onClick={() =>
                            setLightbox({
                              url: action.action_frame_url!,
                              caption: `${ingredient.name} action — original source frame`,
                              ts: action.action_frame_timestamp_sec,
                            })
                          }
                          className="relative w-full rounded-xl overflow-hidden bg-parchment border border-line group block"
                        >
                          <img
                            src={action.action_frame_url}
                            alt={`${ingredient.name} action from original video`}
                            className="w-full max-h-72 object-cover"
                          />
                          <span className="absolute bottom-2.5 right-2.5 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-ink/75 text-white text-[11px] font-semibold">
                            <ZoomIn className="w-3 h-3" /> Inspect source frame
                          </span>
                        </button>
                      ) : (
                        <div className="rounded-lg border border-dashed border-line bg-card px-3 py-2 text-[11px] text-ink-muted">
                          No exact source frame was confirmed for this ingredient action.
                        </div>
                      )}
                    </div>
                  ))}

                {/* Original Cook's Wording */}
                <div className="rounded-xl bg-forest-soft/45 border border-forest/15 p-4 space-y-1">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-forest">
                    Original Cook’s Wording
                  </p>
                  <p className="text-sm font-medium text-ink italic leading-relaxed">
                    “{step.original_instruction}”
                  </p>
                </div>

                {/* Beginner-friendly Explanation (separate layer) */}
                {step.beginner_instruction && (
                  <div className="rounded-xl bg-cream border border-dashed border-turmeric/60 p-4 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#7E570E]">
                        Beginner-Friendly Explanation
                      </p>
                      <ProvenanceBadge provenance="ai_suggestion" short />
                    </div>
                    <p className="text-sm text-ink leading-relaxed">{step.beginner_instruction}</p>
                  </div>
                )}

                {/* Visual Cues & Observations */}
                {(step.visual_cues.length > 0 || step.visual_observations.length > 0) && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold text-ink inline-flex items-center gap-1.5">
                      <Eye className="w-3.5 h-3.5 text-terracotta" />
                      What to look for (cooking cues)
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {step.visual_cues.map((cue, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-terracotta-soft text-terracotta-dark text-xs font-medium border border-terracotta/15"
                        >
                          {cue.description}
                        </span>
                      ))}
                    </div>
                    {step.visual_observations.length > 0 && (
                      <ul className="list-disc pl-5 text-xs text-ink-muted space-y-1">
                        {step.visual_observations.map((obs, idx) => (
                          <li key={idx}>{obs}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}

                {/* Uncertainty note */}
                {step.uncertainty_note && (
                  <div className="rounded-lg bg-parchment/70 border border-line px-3 py-2 text-xs text-ink-muted flex items-start gap-2">
                    <HelpCircle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>
                      <strong className="text-ink">Uncertainty note:</strong> {step.uncertainty_note}
                    </span>
                  </div>
                )}

                {/* Tips, Mistakes & Recovery */}
                {(step.beginner_tips.length > 0 ||
                  step.common_mistakes.length > 0 ||
                  step.recovery_guidance.length > 0) && (
                  <div className="grid sm:grid-cols-2 gap-3 pt-2">
                    {step.beginner_tips.length > 0 && (
                      <div className="rounded-xl bg-parchment/40 border border-line p-3 space-y-1.5">
                        <p className="text-xs font-semibold text-forest inline-flex items-center gap-1">
                          <Lightbulb className="w-3.5 h-3.5" /> Beginner Tips
                        </p>
                        <ul className="text-xs text-ink-muted space-y-1 list-disc pl-4">
                          {step.beginner_tips.map((t, i) => (
                            <li key={i}>{t}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {step.common_mistakes.length > 0 && (
                      <div className="rounded-xl bg-terracotta-soft/40 border border-terracotta/15 p-3 space-y-1.5">
                        <p className="text-xs font-semibold text-terracotta-dark inline-flex items-center gap-1">
                          <AlertTriangle className="w-3.5 h-3.5" /> Common Mistakes
                        </p>
                        <ul className="text-xs text-ink-muted space-y-1 list-disc pl-4">
                          {step.common_mistakes.map((m, i) => (
                            <li key={i}>{m}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {step.recovery_guidance.length > 0 && (
                      <div className="sm:col-span-2 rounded-xl bg-turmeric-soft/50 border border-turmeric/30 p-3 space-y-1.5">
                        <p className="text-xs font-semibold text-[#7E570E] inline-flex items-center gap-1">
                          <ShieldAlert className="w-3.5 h-3.5" /> If Something Goes Wrong (AI Suggestion)
                        </p>
                        <div className="space-y-1.5">
                          {step.recovery_guidance.map((tip, i) => (
                            <p key={i} className="text-xs text-ink leading-relaxed">
                              <strong className="text-ink">{tip.issue}:</strong> {tip.suggestion}
                              {tip.safety_note && (
                                <span className="block text-[11px] text-red-700 mt-0.5">
                                  Safety: {tip.safety_note}
                                </span>
                              )}
                            </p>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Key Glossary Terms */}
                {step.key_terms.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {step.key_terms.map((gt, i) => (
                      <span
                        key={i}
                        className="text-[11px] px-2.5 py-1 rounded-lg bg-card border border-line text-ink-muted"
                      >
                        <strong className="text-forest">{gt.term}:</strong> {gt.explanation}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </article>
          ))}

          {recipe.general_beginner_notes.length > 0 && (
            <div className="cookbook-card p-5 space-y-2 bg-parchment/35">
              <h3 className="font-display text-lg font-bold text-ink">General Beginner Notes</h3>
              <ul className="list-disc pl-5 text-sm text-ink-muted space-y-1">
                {recipe.general_beginner_notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          )}
        </section>
      </div>

      {lightbox && (
        <FrameLightbox
          imageUrl={lightbox.url}
          caption={lightbox.caption}
          timestampSec={lightbox.ts}
          onClose={() => setLightbox(null)}
        />
      )}
    </div>
  );
};
