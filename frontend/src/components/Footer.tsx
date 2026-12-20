import React from "react";
import { Link } from "react-router-dom";
import { ChefHat } from "lucide-react";

export const Footer: React.FC = () => {
  return (
    <footer className="border-t border-line/70 bg-[#f3ecde]/55 mt-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 text-sm text-ink-muted">
        <div className="flex items-center gap-2.5">
          <span className="w-8 h-8 rounded-full bg-forest text-cream flex items-center justify-center">
            <ChefHat className="w-4 h-4" />
          </span>
          <div>
            <p className="font-display text-lg font-semibold text-ink leading-none">Andaaz Se</p>
            <p className="text-xs mt-1.5">
              Preserve the recipe. Understand the process. Cook with confidence.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-5 text-xs font-medium">
          <Link to="/upload" className="hover:text-forest transition-colors">
            Upload Video
          </Link>
          <Link to="/recipes" className="hover:text-forest transition-colors">
            Recipe Library
          </Link>
          <Link to="/recipes/sample-dadi-dal-tadka" className="hover:text-forest transition-colors">
            Sample Recipe
          </Link>
        </div>
      </div>
    </footer>
  );
};
