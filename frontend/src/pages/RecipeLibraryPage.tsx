import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  BookOpen,
  Clock,
  Loader2,
  PlusCircle,
  Trash2,
  Users,
  Utensils,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { PageIntro } from "../components/PageIntro";
import { RecipeVisualFallback } from "../components/RecipeVisualFallback";
import { deleteRecipe, fetchRecipes } from "../lib/api";
import { getStockCulinaryImage } from "../lib/stockImages";
import type { RecipeListItem } from "../types";

export const RecipeLibraryPage: React.FC = () => {
  const [recipes, setRecipes] = useState<RecipeListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchRecipes();
      setRecipes(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load recipes.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (e: React.MouseEvent, recipe: RecipeListItem) => {
    e.preventDefault();
    e.stopPropagation();
    if (!window.confirm(`Remove "${recipe.title}" from your library?`)) return;
    setDeletingId(recipe.recipe_id);
    try {
      await deleteRecipe(recipe.recipe_id);
      setRecipes((prev) => prev.filter((r) => r.recipe_id !== recipe.recipe_id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete recipe.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 animate-fade-in">
      <PageIntro
        eyebrow="Your kitchen archive"
        title="A beautiful library of family recipes."
        description="Open a generated visual recipe book or continue into live guided cooking."
        actions={
          <Link to="/upload" className="btn-primary">
            <PlusCircle className="w-4 h-4" />
            Create a recipe book
          </Link>
        }
      />

      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
          <button onClick={load} className="ml-auto font-semibold underline">
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="py-20 flex flex-col items-center justify-center gap-3 text-ink-muted">
          <Loader2 className="w-7 h-7 animate-spin text-forest" />
          <p className="text-sm">Loading your recipes...</p>
        </div>
      ) : recipes.length === 0 ? (
        <div className="quiet-panel p-10 sm:p-14 text-center space-y-4 mt-10">
          <span className="w-14 h-14 rounded-2xl bg-forest-soft text-forest inline-flex items-center justify-center">
            <BookOpen className="w-7 h-7" />
          </span>
          <h2 className="text-2xl font-bold text-ink">No recipes yet</h2>
          <p className="text-sm text-ink-muted max-w-md mx-auto">
            Upload your first family cooking video to extract actual cooking stages, preserve the
            cook’s wording, and generate a visual recipe book.
          </p>
          <Link to="/upload" className="btn-primary">
            <PlusCircle className="w-4 h-4" />
            Upload Your First Video
          </Link>
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 mt-10">
          {recipes.map((recipe, index) => {
            const targetUrl =
              recipe.processing_status === "ready"
                ? `/recipes/${recipe.recipe_id}`
                : `/recipes/${recipe.recipe_id}/processing`;

            return (
              <Link
                key={recipe.recipe_id}
                to={targetUrl}
                className="overflow-hidden rounded-[1.5rem] border border-line/80 bg-card flex flex-col group hover:shadow-warm hover:-translate-y-1 transition-all duration-300"
              >
                <div className="relative aspect-[4/3] bg-parchment overflow-hidden">
                  <RecipeVisualFallback
                    title={recipe.title}
                    caption="Stock culinary image"
                    imageUrl={getStockCulinaryImage(`${recipe.recipe_id}-${index}`)}
                    compact
                  />
                  <div className="absolute top-4 left-4 flex items-center gap-1.5">
                    <StatusBadge status={recipe.processing_status} />
                    {recipe.is_sample && (
                      <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-turmeric text-white shadow-soft">
                        Sample
                      </span>
                    )}
                  </div>
                  {!recipe.is_sample && (
                    <button
                      type="button"
                      onClick={(e) => handleDelete(e, recipe)}
                      disabled={deletingId === recipe.recipe_id}
                      title="Delete recipe"
                      className="absolute top-4 right-4 w-9 h-9 rounded-full bg-card/95 text-ink-muted hover:text-red-600 hover:bg-white flex items-center justify-center shadow-soft transition-colors"
                    >
                      {deletingId === recipe.recipe_id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="w-3.5 h-3.5" />
                      )}
                    </button>
                  )}
                </div>

                <div className="p-5 sm:p-6 flex-1 flex flex-col gap-4">
                  <div className="space-y-1">
                    <h2 className="font-display text-2xl font-semibold text-ink line-clamp-2 group-hover:text-forest transition-colors">
                      {recipe.title}
                    </h2>
                    <p className="text-xs text-ink-muted line-clamp-2">
                      {recipe.description || "Processing uploaded cooking video..."}
                    </p>
                  </div>

                  <div className="mt-auto pt-4 border-t border-line/70 flex flex-wrap items-center gap-3 text-xs text-ink-muted">
                    <span className="inline-flex items-center gap-1">
                      <Utensils className="w-3.5 h-3.5 text-terracotta" />
                      {recipe.ingredient_count} ingredients
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-forest" />
                      {recipe.step_count} steps
                    </span>
                    {recipe.original_servings && (
                      <span className="inline-flex items-center gap-1">
                        <Users className="w-3.5 h-3.5" />
                        Serves {recipe.original_servings}
                      </span>
                    )}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
};
