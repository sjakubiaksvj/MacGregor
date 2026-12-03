import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Toaster } from "sonner";
import App from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
    <Toaster
      position="bottom-left"
      toastOptions={{
        style: {
          borderRadius: 14,
          border: "1px solid #1B2F43",
          boxShadow: "none",
          background: "#0D1B29",
          color: "#EEF3F8",
          fontFamily: "var(--font-sans)",
        },
      }}
    />
  </StrictMode>,
);
