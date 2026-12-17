import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { BRAND_NAME } from "@/config/brand";
import { HostMenu } from "@/components/auth/HostMenu";

export const MakerTop = ({ back }) => (
  <header className="maker-top">
    <Link to="/" className="wordmark" data-testid="wordmark-link">{BRAND_NAME}</Link>
    <div className="maker-top-right">
      {back && (
        <Link to={back} className="back-link" data-testid="back-link"><ArrowLeft size={16} /> back</Link>
      )}
      <HostMenu />
    </div>
  </header>
);
