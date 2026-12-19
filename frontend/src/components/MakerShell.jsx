import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { PearlLayout } from "@/components/PearlLayout";

// the host side's frame (sign-in and the pearl page): its own download, so guests never fetch it
export default function MakerShell() {
  return <ClerkAuthProvider><PearlLayout /></ClerkAuthProvider>;
}
