import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AdminRoute from "./components/AdminRoute";
import DashboardLayout from "./components/DashboardLayout";

import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import DashboardOverview from "./pages/DashboardOverview";
import ScanJobPage from "./pages/ScanJobPage";
import MessageAnalyzerPage from "./pages/MessageAnalyzerPage";
import UrlCheckerPage from "./pages/UrlCheckerPage";
import PdfInspectorPage from "./pages/PdfInspectorPage";
import ScanHistoryPage from "./pages/ScanHistoryPage";
import CommunityAlertsPage from "./pages/CommunityAlertsPage";
import ReportScamPage from "./pages/ReportScamPage";
import SafetyTipsPage from "./pages/SafetyTipsPage";
import NotificationsPage from "./pages/NotificationsPage";
import ProfilePage from "./pages/ProfilePage";
import AdminOverviewPage from "./pages/admin/AdminOverviewPage";
import PendingReportsPage from "./pages/admin/PendingReportsPage";
import AdminAlertsPage from "./pages/admin/AdminAlertsPage";
import ModelPerformancePage from "./pages/admin/ModelPerformancePage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Protected Student Dashboard Routes */}
          <Route
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<DashboardOverview />} />
            <Route path="/scan-job" element={<ScanJobPage />} />
            <Route path="/message-analyzer" element={<MessageAnalyzerPage />} />
            <Route path="/url-checker" element={<UrlCheckerPage />} />
            <Route path="/pdf-inspector" element={<PdfInspectorPage />} />
            <Route path="/scan-history" element={<ScanHistoryPage />} />
            <Route path="/community-alerts" element={<CommunityAlertsPage />} />
            <Route path="/report-scam" element={<ReportScamPage />} />
            <Route path="/safety-tips" element={<SafetyTipsPage />} />
            <Route path="/notifications" element={<NotificationsPage />} />
            <Route path="/profile" element={<ProfilePage />} />

            {/* Role-Protected Admin Routes */}
            <Route
              path="/admin"
              element={
                <AdminRoute>
                  <AdminOverviewPage />
                </AdminRoute>
              }
            />
            <Route
              path="/admin/pending-reports"
              element={
                <AdminRoute>
                  <PendingReportsPage />
                </AdminRoute>
              }
            />
            <Route
              path="/admin/alerts"
              element={
                <AdminRoute>
                  <AdminAlertsPage />
                </AdminRoute>
              }
            />
            <Route
              path="/admin/model-performance"
              element={
                <AdminRoute>
                  <ModelPerformancePage />
                </AdminRoute>
              }
            />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
