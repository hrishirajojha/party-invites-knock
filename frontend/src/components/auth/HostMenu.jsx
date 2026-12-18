import { Link, useLocation, useNavigate } from "react-router-dom";
import { Show, useClerk, useUser } from "@clerk/react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { HOSTAUTH } from "@/constants/testIds";

const Signed = () => {
  const { user } = useUser();
  const { signOut } = useClerk();
  const navigate = useNavigate();
  const initial = (user?.firstName || user?.primaryEmailAddress?.emailAddress || "?")[0].toUpperCase();
  return (
    <nav className="host-menu" data-testid={HOSTAUTH.menu}>
      <Link to="/parties" className="host-menu-link" data-testid={HOSTAUTH.myParties}>my invites</Link>
      <DropdownMenu>
        <DropdownMenuTrigger className="host-initial" aria-label={`account menu for ${user?.fullName || "you"}`} data-testid={HOSTAUTH.initial}>
          {initial}
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="host-dropdown">
          <DropdownMenuLabel className="host-dropdown-who">{user?.primaryEmailAddress?.emailAddress}</DropdownMenuLabel>
          <DropdownMenuItem className="host-dropdown-item" onSelect={() => { navigate("/"); signOut({ redirectUrl: "/" }); }} data-testid={HOSTAUTH.signOut}>
            sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </nav>
  );
};

const SignInPill = () => {
  const { pathname } = useLocation();
  if (pathname.startsWith("/sign-in") || pathname.startsWith("/sign-up")) return null;
  return <Link to="/sign-in?next=%2Fparties" className="pill sign-pill" data-testid={HOSTAUTH.signInPill}>sign in</Link>;
};

export const HostMenu = () => (
  <>
    <Show when="signed-in"><Signed /></Show>
    <Show when="signed-out"><SignInPill /></Show>
  </>
);
