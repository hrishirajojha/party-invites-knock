import { Link, useNavigate } from "react-router-dom";
import { Show, useClerk, useUser } from "@clerk/react";
import { HOSTAUTH } from "@/constants/testIds";

const Signed = () => {
  const { user } = useUser();
  const { signOut } = useClerk();
  const navigate = useNavigate();
  const initial = (user?.firstName || user?.primaryEmailAddress?.emailAddress || "?")[0].toUpperCase();
  return (
    <nav className="host-menu" data-testid={HOSTAUTH.menu}>
      <Link to="/parties" className="host-menu-link" data-testid={HOSTAUTH.myParties}>my parties</Link>
      <span className="host-initial" aria-label={`signed in as ${user?.fullName || ""}`} data-testid={HOSTAUTH.initial}>{initial}</span>
      <button type="button" className="host-menu-link" onClick={() => { navigate("/"); signOut({ redirectUrl: "/" }); }} data-testid={HOSTAUTH.signOut}>sign out</button>
    </nav>
  );
};

export const HostMenu = () => <Show when="signed-in"><Signed /></Show>;
