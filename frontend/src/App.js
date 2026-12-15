import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import HomePage from "@/pages/Home";
import PickLookPage from "@/pages/PickLook";
import EditorPage from "@/pages/Editor";
import ManagePage from "@/pages/Manage";
import GuestPage from "@/pages/Guest";
import StudioPage from "@/pages/Studio";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/make/:occasion" element={<PickLookPage />} />
        <Route path="/make/:occasion/:templateId" element={<EditorPage />} />
        <Route path="/manage/:id" element={<ManagePage />} />
        <Route path="/i/:id" element={<GuestPage />} />
        <Route path="/studio" element={<StudioPage />} />
        <Route path="*" element={<HomePage />} />
      </Routes>
      <Toaster position="bottom-center" />
    </BrowserRouter>
  );
}
