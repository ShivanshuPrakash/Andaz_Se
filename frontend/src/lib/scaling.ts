import type { Ingredient } from "../types";

export interface ScaledDisplayIngredient extends Ingredient {
  scaledQuantity: number | null;
  scaledDisplay: string;
  isScaledNow: boolean;
  scalingNote: string | null;
}

export function formatQuantity(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  if (Math.abs(rounded - Math.round(rounded)) < 0.01) {
    return String(Math.round(rounded));
  }
  return rounded.toFixed(2).replace(/\.?0+$/, "");
}

/**
 * Deterministic serving scaler mirroring the backend:
 * New quantity = Original quantity * (New servings / Original servings)
 * Qualitative / missing amounts are NEVER invented or scaled numerically.
 */
export function scaleIngredients(
  ingredients: Ingredient[],
  originalServings: number | null | undefined,
  targetServings: number
): ScaledDisplayIngredient[] {
  const canScaleRatio =
    typeof originalServings === "number" &&
    originalServings > 0 &&
    targetServings > 0;
  const ratio = canScaleRatio ? targetServings / originalServings : 1;

  return ingredients.map((ing) => {
    const hasNumeric =
      typeof ing.original_quantity === "number" &&
      ing.original_quantity > 0 &&
      Boolean(ing.unit && ing.unit.trim());

    if (hasNumeric && canScaleRatio && ing.original_quantity != null) {
      const scaledQty = Math.round(ing.original_quantity * ratio * 100) / 100;
      return {
        ...ing,
        scaledQuantity: scaledQty,
        scaledDisplay: `${formatQuantity(scaledQty)} ${ing.unit}`,
        isScaledNow: targetServings !== originalServings,
        scalingNote:
          targetServings !== originalServings
            ? `Scaled from ${formatQuantity(ing.original_quantity)} ${ing.unit} (for ${originalServings})`
            : null,
      };
    }

    if (hasNumeric && ing.original_quantity != null) {
      return {
        ...ing,
        scaledQuantity: null,
        scaledDisplay: `${formatQuantity(ing.original_quantity)} ${ing.unit}`,
        isScaledNow: false,
        scalingNote: "Original serving count unknown — preserved as-is.",
      };
    }

    return {
      ...ing,
      scaledQuantity: null,
      scaledDisplay: "Not precisely measured",
      isScaledNow: false,
      scalingNote: "Qualitative amount — adjust to taste (not scaled numerically).",
    };
  });
}
