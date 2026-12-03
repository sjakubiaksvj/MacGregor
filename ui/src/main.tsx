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
          borderRadius: 3,
          border: "1px solid #DEDCD3",
          boxShadow: "none",
          background: "#FFFFFF",
          color: "#0C2338",
          fontFamily: "var(--font-sans)",
        },
      }}
    />
  </StrictMode>,
);
