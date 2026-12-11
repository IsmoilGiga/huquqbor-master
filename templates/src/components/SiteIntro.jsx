import { useEffect, useState } from "react";
import { Mark } from "./brand";
import "./SiteIntro.css";

// Mounted beside the router, so navigation never restarts the intro.
export default function SiteIntro() {
  const [visible, setVisible] = useState(() =>
    !/^\/(?:emergency|pay|oneid)(?:\/|$)/i.test(window.location.pathname) &&
    window.matchMedia("(prefers-reduced-motion: no-preference)").matches
  );

  useEffect(() => {
    if (!visible) return;
    const dismiss = () => setVisible(false);
    const timer = window.setTimeout(dismiss, 3000);
    window.addEventListener("keydown", dismiss);
    window.addEventListener("wheel", dismiss, { passive: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", dismiss);
      window.removeEventListener("wheel", dismiss);
    };
  }, [visible]);

  if (!visible) return null;
  return (
    <div className="site-intro" aria-hidden="true"
      onClick={() => setVisible(false)}
      onAnimationEnd={event => {
        if (event.target === event.currentTarget) setVisible(false);
      }}>
      <div className="site-intro-brand">
        <div className="site-intro-seal"><Mark size={104} /></div>
        <span>HuquqBor</span>
      </div>
    </div>
  );
}

