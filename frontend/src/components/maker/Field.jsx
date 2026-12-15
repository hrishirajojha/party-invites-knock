export const Field = ({ label, hint, htmlFor, children }) => (
  <div className="field">
    <label className="mono-label" htmlFor={htmlFor}>{label}</label>
    {children}
    {hint && <p className="field-hint">{hint}</p>}
  </div>
);
