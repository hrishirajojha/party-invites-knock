import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import HoldingPage from "@/pages/Holding";
import StudioPage from "@/pages/Studio";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/studio" element={<StudioPage />} />
        <Route path="*" element={<HoldingPage />} />
      </Routes>
      <Toaster position="bottom-center" />
    </BrowserRouter>
  );
}
