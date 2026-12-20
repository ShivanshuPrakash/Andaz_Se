import React from "react";
import { ChefHat } from "lucide-react";

interface Props {
  title: string;
  caption?: string;
  compact?: boolean;
  imageUrl?: string;
}

export const RecipeVisualFallback: React.FC<Props> = ({
  title,
  caption,
  compact = false,
  imageUrl,
}) => (
  <div className={`relative w-full h-full ${compact ? "min-h-40" : "min-h-64"} overflow-hidden bg-[#efe4d2]`}>
    {imageUrl ? (
      <img
        src={imageUrl}
        alt={`Stock culinary image for ${title}`}
        className="w-full h-full object-cover"
      />
    ) : (
      <div className="w-full h-full flex flex-col items-center justify-center text-center px-6 py-8 text-forest">
        <div className="relative w-24 h-24 rounded-full border border-forest/20 bg-card/70 flex items-center justify-center shadow-soft">
          <span className="absolute -top-2 -right-3 w-7 h-7 rounded-full bg-terracotta-soft border border-terracotta/20" />
          <ChefHat className="w-10 h-10" />
        </div>
        <p className="font-display text-xl font-semibold text-ink mt-5">{title}</p>
      </div>
    )}
    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink/80 via-ink/35 to-transparent p-5 pt-16">
      <p className="font-display text-xl font-semibold text-white">{title}</p>
      {caption && <p className="text-xs text-white/75 mt-1">{caption}</p>}
    </div>
  </div>
);
