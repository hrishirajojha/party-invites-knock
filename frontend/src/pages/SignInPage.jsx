import { useSearchParams } from "react-router-dom";
import { SignIn, SignUp } from "@clerk/react";
import { MakerTop } from "@/components/maker/MakerTop";
import { safeNext } from "@/lib/host";
import { HOSTAUTH } from "@/constants/testIds";

export default function SignInPage({ up = false }) {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const q = `?next=${encodeURIComponent(next)}`;
  return (
    <main className="maker fade-in sign-page" data-testid={HOSTAUTH.page}>
      <MakerTop />
      <h1 className="headline">Sign in to <em>send it</em></h1>
      <p className="sign-line" data-testid={HOSTAUTH.line}>sign in to send your invite and keep your guest list</p>
      <div className="sign-box">
        {up
          ? <SignUp routing="path" path="/sign-up" signInUrl={`/sign-in${q}`} forceRedirectUrl={next} />
          : <SignIn routing="path" path="/sign-in" signUpUrl={`/sign-up${q}`} withSignUp forceRedirectUrl={next} signUpForceRedirectUrl={next} />}
      </div>
      <p className="sign-privacy" data-testid={HOSTAUTH.privacy}>
        we keep only your name and email, to show your parties and tell you when guests reply. guests never sign in.
      </p>
    </main>
  );
}
