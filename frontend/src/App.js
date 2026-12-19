import "@/App.css";
import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";

// every page is its own download: a guest opening an invite fetches only the invite page
const GuestPage = lazy(() => import("@/pages/Guest"));
const StudioPage = lazy(() => import("@/pages/Studio"));
const TryOpeningPage = lazy(() => import("@/pages/TryOpening"));
const MakerShell = lazy(() => import("@/components/MakerShell"));
const Gated = lazy(() => import("@/components/auth/GatedPage"));
const HomePage = lazy(() => import("@/pages/Home"));
const PickLookPage = lazy(() => import("@/pages/PickLook"));
const EditorPage = lazy(() => import("@/pages/Editor"));
const ManagePage = lazy(() => import("@/pages/Manage"));
const SignInPage = lazy(() => import("@/pages/SignInPage"));
const PartiesPage = lazy(() => import("@/pages/Parties"));
const PartyPage = lazy(() => import("@/pages/Party"));
const PartyOutPage = lazy(() => import("@/pages/PartyOut"));

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={null}>
        <Routes>
          {/* guests and the studio never load sign-in */}
          <Route path="/i/:id" element={<GuestPage />} />
          <Route path="/studio" element={<StudioPage />} />
          <Route path="/try-opening/:occasion" element={<TryOpeningPage />} />
          <Route element={<MakerShell />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/make/:occasion" element={<PickLookPage />} />
            <Route path="/make/:occasion/:templateId" element={<EditorPage />} />
            <Route path="/manage/:id" element={<ManagePage />} />
            <Route path="/sign-in/*" element={<SignInPage />} />
            <Route path="/sign-up/*" element={<SignInPage up />} />
            <Route path="/parties" element={<Gated><PartiesPage /></Gated>} />
            <Route path="/parties/:id" element={<Gated><PartyPage /></Gated>} />
            <Route path="/parties/:id/out" element={<Gated><PartyOutPage /></Gated>} />
            <Route path="*" element={<HomePage />} />
          </Route>
        </Routes>
      </Suspense>
      <Toaster position="bottom-center" />
    </BrowserRouter>
  );
}
