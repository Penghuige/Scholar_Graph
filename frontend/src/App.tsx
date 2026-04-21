import { Navigate, Route, Routes } from "react-router-dom";

import { BookmarksPage } from "./pages/BookmarksPage";
import { ComparePage } from "./pages/ComparePage";
import { DemoGraphPage } from "./pages/DemoGraphPage";
import { DemoPaperPage } from "./pages/DemoPaperPage";
import RecommendationsPage from "./pages/RecommendationsPage";

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate replace to="/demo/paper" />} />
      <Route path="/demo/paper" element={<DemoPaperPage />} />
      <Route path="/demo/graph" element={<DemoGraphPage />} />
      <Route path="/demo/recommend" element={<RecommendationsPage />} />
      <Route path="/demo/compare" element={<ComparePage />} />
      <Route path="/bookmarks" element={<BookmarksPage />} />
      <Route path="*" element={<Navigate replace to="/demo/paper" />} />
    </Routes>
  );
}

export default App;
