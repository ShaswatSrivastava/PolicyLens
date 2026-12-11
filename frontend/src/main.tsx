import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

// Ensure bright Government Ivory theme even if an older theme key was cached
document.documentElement.classList.remove("dark");
localStorage.removeItem("policylens_theme");

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
