import React, { useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { BookOpen, ChefHat, Menu, PlusCircle, Sparkles, X } from "lucide-react";

const navItemClass = ({ isActive }: { isActive: boolean }) =>
  `inline-flex items-center gap-2 px-3.5 py-2 rounded-full text-sm font-medium transition-all ${
    isActive
      ? "bg-forest text-white shadow-soft"
      : "text-ink-muted hover:text-forest hover:bg-forest-soft/60"
  }`;

const cookingNavItemClass = ({ isActive }: { isActive: boolean }) =>
  `inline-flex items-center gap-2 px-3.5 py-2 rounded-full text-sm font-medium transition-all ${
    isActive
      ? "bg-[#eaa84a] text-[#241c16] shadow-soft"
      : "text-[#c9bcb0] hover:text-[#f8f1e7] hover:bg-white/8"
  }`;

export const Navbar: React.FC = () => {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const isCookingMode = location.pathname.includes("/cook");
  const isLandingMode = location.pathname === "/";
  const isDarkMode = isCookingMode || isLandingMode;
  const itemClass = isDarkMode ? cookingNavItemClass : navItemClass;

  return (
    <header
      className={`sticky top-0 z-40 border-b backdrop-blur-xl ${
        isDarkMode
          ? "border-white/10 bg-[#171310]/95"
          : "border-line/70 bg-cream/92"
      }`}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-[4.5rem] flex items-center justify-between gap-4">
        <Link to="/" className="flex items-center gap-2.5 group">
          <span
            className={`w-10 h-10 rounded-full flex items-center justify-center shadow-soft transition-colors ${
              isDarkMode
                ? "bg-[#eaa84a] text-[#241c16]"
                : "bg-forest text-cream group-hover:bg-forest-dark"
            }`}
          >
            <ChefHat className="w-5 h-5" />
          </span>
          <div className="leading-tight">
            <span
              className={`font-display text-xl font-semibold tracking-tight block ${
                isDarkMode ? "text-[#f8f1e7]" : "text-ink"
              }`}
            >
              Andaaz Se
            </span>
            <span
              className={`text-[10px] uppercase tracking-[0.16em] hidden sm:block ${
                isDarkMode ? "text-[#c9bcb0]" : "text-ink-muted"
              }`}
            >
              The family recipe archive
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1">
          <NavLink to="/recipes" className={itemClass}>
            <BookOpen className="w-4 h-4" />
            Recipe Library
          </NavLink>
          <NavLink to="/upload" className={itemClass}>
            <PlusCircle className="w-4 h-4" />
            Create Recipe Book
          </NavLink>
          <Link
            to="/recipes/sample-dadi-dal-tadka/cook"
            className="btn-accent ml-2 py-2 px-4"
          >
            <Sparkles className="w-4 h-4" />
            Cooking Assistant
          </Link>
        </nav>

        <button
          type="button"
          className={`md:hidden p-2 rounded-lg transition-colors ${
            isDarkMode
              ? "text-[#f8f1e7] hover:bg-white/8"
              : "text-ink hover:bg-parchment"
          }`}
          onClick={() => setOpen((v) => !v)}
          aria-label="Toggle navigation menu"
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {open && (
        <div
          className={`md:hidden border-t px-4 py-4 flex flex-col gap-1.5 ${
            isDarkMode
              ? "border-white/10 bg-[#171310]"
              : "border-line bg-cream"
          }`}
        >
          <NavLink to="/recipes" className={itemClass} onClick={() => setOpen(false)}>
            <BookOpen className="w-4 h-4" />
            Recipe Library
          </NavLink>
          <NavLink to="/upload" className={itemClass} onClick={() => setOpen(false)}>
            <PlusCircle className="w-4 h-4" />
            Create Recipe Book
          </NavLink>
          <Link
            to="/recipes/sample-dadi-dal-tadka/cook"
            className="btn-accent mt-1 w-full"
            onClick={() => setOpen(false)}
          >
            <Sparkles className="w-4 h-4" />
            Cooking Assistant
          </Link>
        </div>
      )}
    </header>
  );
};
