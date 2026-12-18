import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { SignInGate } from "@/components/auth/SignInGate";
import SignInPage from "@/pages/SignInPage";
import PartiesPage from "@/pages/Parties";
import PartyPage from "@/pages/Party";
import PartyOutPage from "@/pages/PartyOut";
import { Toaster } from "@/components/ui/sonner";
import HomePage from "@/pages/Home";
import PickLookPage from "@/pages/PickLook";
import EditorPage from "@/pages/Editor";
import ManagePage from "@/pages/Manage";
import GuestPage from "@/pages/Guest";
import StudioPage from "@/pages/Studio";
import TryOpeningPage from "@/pages/TryOpening";
import { PearlLayout } from "@/components/PearlLayout";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* guests and the studio never load sign-in */}
        <Route path="/i/:id" element={<GuestPage />} />
        <Route path="/studio" element={<StudioPage />} />
        <Route path="/try-opening/:occasion" element={<TryOpeningPage />} />
        <Route element={<ClerkAuthProvider><PearlLayout /></ClerkAuthProvider>}>
          <Route path="/" element={<HomePage />} />
          <Route path="/make/:occasion" element={<PickLookPage />} />
          <Route path="/make/:occasion/:templateId" element={<EditorPage />} />
          <Route path="/manage/:id" element={<ManagePage />} />
          <Route path="/sign-in/*" element={<SignInPage />} />
          <Route path="/sign-up/*" element={<SignInPage up />} />
          <Route path="/parties" element={<SignInGate><PartiesPage /></SignInGate>} />
          <Route path="/parties/:id" element={<SignInGate><PartyPage /></SignInGate>} />
          <Route path="/parties/:id/out" element={<SignInGate><PartyOutPage /></SignInGate>} />
          <Route path="*" element={<HomePage />} />
        </Route>
      </Routes>
      <Toaster position="bottom-center" />
    </BrowserRouter>
  );
}
