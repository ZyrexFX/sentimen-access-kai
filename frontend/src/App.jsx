import { lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext.jsx";
import ProtectedRoute from "./auth/ProtectedRoute.jsx";
import Layout from "./components/Layout.jsx";
import ScrollToTop from "./components/ScrollToTop.jsx";
import BatchPage from "./pages/BatchPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import PredictPage from "./pages/PredictPage.jsx";
import PredictionsPage from "./pages/PredictionsPage.jsx";
import ReviewsPage from "./pages/ReviewsPage.jsx";

// Halaman dengan grafik dimuat terpisah agar bundel awal tetap ringan.
const DashboardPage = lazy(() => import("./pages/DashboardPage.jsx"));
const ModelPage = lazy(() => import("./pages/ModelPage.jsx"));

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ScrollToTop />
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<PredictPage />} />
            <Route path="login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="reviews" element={<ReviewsPage />} />
              <Route path="predictions" element={<PredictionsPage />} />
              <Route path="batch" element={<BatchPage />} />
              <Route path="model" element={<ModelPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
