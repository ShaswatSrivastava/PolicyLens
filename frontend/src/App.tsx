import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import { LanguageProvider } from "@/context/LanguageContext";
import { MainLayout } from "@/layouts/MainLayout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage, RegisterPage } from "@/pages/AuthPages";
import { DashboardPage } from "@/pages/DashboardPage";
import { ExploreSchemesPage } from "@/pages/ExploreSchemesPage";
import { SchemeDetailsPage } from "@/pages/SchemeDetailsPage";
import { EligibilityCheckerPage } from "@/pages/EligibilityCheckerPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { ChecklistsPage } from "@/pages/ChecklistsPage";
import { SchemeSyncPage } from "@/pages/SchemeSyncPage";

export function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <BrowserRouter>
          <MainLayout>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/schemes" element={<ExploreSchemesPage />} />
              <Route path="/schemes/:id" element={<SchemeDetailsPage />} />
              <Route path="/eligibility" element={<EligibilityCheckerPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/sync-scheme" element={<SchemeSyncPage />} />
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/checklists"
                element={
                  <ProtectedRoute>
                    <ChecklistsPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </MainLayout>
        </BrowserRouter>
      </AuthProvider>
    </LanguageProvider>
  );
}

export default App;
