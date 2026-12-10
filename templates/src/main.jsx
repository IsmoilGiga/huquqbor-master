import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/golos-text/400.css";
import "@fontsource/golos-text/500.css";
import "@fontsource/golos-text/600.css";
import "@fontsource/golos-text/700.css";
import "@fontsource/literata/400.css";
import "@fontsource/literata/600.css";
import "@fontsource/literata/700.css";
import "./styles.css";
import App from "./App";
import SiteIntro from "./components/SiteIntro";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
    <SiteIntro />
  </StrictMode>
);
