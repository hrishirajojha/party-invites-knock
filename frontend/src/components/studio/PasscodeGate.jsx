import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { BRAND_NAME } from "@/config/brand";
import { STUDIO } from "@/constants/testIds";

export const PasscodeGate = ({ onToken }) => {
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/studio/login", { passcode: code });
      onToken(data.token);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="gate fade-in">
      <p className="wordmark">{BRAND_NAME}</p>
      <h1 className="headline">the <em>studio</em></h1>
      <form onSubmit={submit} className="gate-form">
        <label className="mono-label" htmlFor="studio-pass">passcode</label>
        <input id="studio-pass" type="password" autoComplete="off" className="ink-input"
          value={code} onChange={(e) => setCode(e.target.value)} data-testid={STUDIO.passcodeInput} />
        <button type="submit" className="pill pill-ink" disabled={busy || !code} data-testid={STUDIO.passcodeSubmit}>
          {busy ? "checking…" : "open studio"}
        </button>
        {error && <p className="form-error" role="alert" data-testid={STUDIO.passcodeError}>{error}</p>}
      </form>
    </main>
  );
};
