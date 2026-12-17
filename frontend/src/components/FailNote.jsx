import { RotateCcw } from "lucide-react";

// Something failed: plain words in ink, and one way to try again.
export const FailNote = ({ text, onRetry, testId, className = "" }) => (
  <div className={`fail-note ${className}`} role="alert" data-testid={testId}>
    <p>{text || "That didn't work. Try again."}</p>
    {onRetry && <button type="button" className="pill" onClick={onRetry} data-testid={testId ? `${testId}-retry` : undefined}><RotateCcw size={14} /> try again</button>}
  </div>
);
