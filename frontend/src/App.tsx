import { Navigate, Route, Routes } from "react-router-dom";

import { DemoGraphPage } from "./pages/DemoGraphPage";
import { DemoPaperPage } from "./pages/DemoPaperPage";

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate replace to="/demo/paper" />} />
      <Route path="/demo/paper" element={<DemoPaperPage />} />
      <Route path="/demo/graph" element={<DemoGraphPage />} />
      <Route path="*" element={<Navigate replace to="/demo/paper" />} />
    </Routes>
  );
}

export default App;
