import { Navigate, useLocation } from "react-router-dom";
import { Show } from "@clerk/react";

// Signed-out hosts go to sign-in and come back here afterwards.
export const SignInGate = ({ children }) => {
  const loc = useLocation();
  const next = encodeURIComponent(loc.pathname + loc.search);
  return (
    <>
      <Show when="signed-in">{children}</Show>
      <Show when="signed-out"><Navigate to={`/sign-in?next=${next}`} replace /></Show>
    </>
  );
};
