import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Footer } from "./components/Footer";
import { Navbar } from "./components/Navbar";
import { CookingAssistantPage } from "./pages/CookingAssistantPage";
import { LandingPage } from "./pages/LandingPage";
import { ProcessingPage } from "./pages/ProcessingPage";
import { RecipeDetailPage } from "./pages/RecipeDetailPage";
import { RecipeLibraryPage } from "./pages/RecipeLibraryPage";
import { UploadPage } from "./pages/UploadPage";

const App: React.FC = () => {
  return (
    <div className="min-h-screen flex flex-col bg-cream text-ink">
      <Navbar />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/recipes" element={<RecipeLibraryPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/recipes/:recipeId/processing" element={<ProcessingPage />} />
          <Route path="/recipes/:recipeId" element={<RecipeDetailPage />} />
          <Route path="/recipes/:recipeId/cook" element={<CookingAssistantPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
    </div>
  );
};

export default App;
