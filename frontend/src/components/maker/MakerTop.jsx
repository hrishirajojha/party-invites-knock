import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { BRAND_NAME } from "@/config/brand";
import { HostMenu } from "@/components/auth/HostMenu";
import { HowToUse } from "@/components/maker/HowToUse";

export const MakerTop = ({ back, home }) => (
  <header className={`maker-top ${home ? "is-home" : ""}`}>
    <Link to="/" className="wordmark" data-testid="wordmark-link">{BRAND_NAME}</Link>
    <div className="maker-top-right">
      {back && (
        <Link to={back} className="back-link" data-testid="back-link"><ArrowLeft size={16} /> back</Link>
      )}
      {home && <HowToUse />}
      <HostMenu />
    </div>
  </header>
);
