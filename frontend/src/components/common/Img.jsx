import { useState } from "react";

// An image that sits on a paper-coloured placeholder and fades in only once it has arrived.
export const Img = ({ className = "", onLoad, ...rest }) => {
  const [done, setDone] = useState(false);
  return (
    <img {...rest} className={`img-wait ${done ? "is-loaded" : ""} ${className}`}
      onLoad={(e) => { setDone(true); onLoad?.(e); }} onError={() => setDone(false)} />
  );
};
