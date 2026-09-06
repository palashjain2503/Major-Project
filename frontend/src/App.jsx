import { Navigate, Route, Routes } from "react-router-dom";

import Circadian from "./pages/Circadian.jsx";
import DashboardLayout from "./pages/DashboardLayout.jsx";
import Fitness from "./pages/Fitness.jsx";
import Insights from "./pages/Insights.jsx";
import Landing from "./pages/Landing.jsx";
import Mental from "./pages/Mental.jsx";
import Sleep from "./pages/Sleep.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/dashboard" element={<DashboardLayout />}>
        <Route index element={<Navigate to="sleep" replace />} />
        <Route path="sleep" element={<Sleep />} />
        <Route path="circadian" element={<Circadian />} />
        <Route path="fitness" element={<Fitness />} />
        <Route path="mental" element={<Mental />} />
        <Route path="insights" element={<Insights />} />
        <Route path="*" element={<Navigate to="sleep" replace />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
