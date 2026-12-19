import { SignInGate } from "@/components/auth/SignInGate";

export default function GatedPage({ children }) {
  return <SignInGate>{children}</SignInGate>;
}
