import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { MotionConfig } from "motion/react";
import "./styles.css";
import { AssistantProvider } from "./lib/assistant";
import { Shell } from "./components/Shell";
import Home from "./pages/Home";
import Command from "./pages/Command";
import Memory from "./pages/Memory";
import Skills from "./pages/Skills";
import ActivityPage from "./pages/Activity";
import Settings from "./pages/Settings";
import Automations from "./pages/Automations";
import Tasks from "./pages/Tasks";
import { PageHead } from "./components/bits";

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/command", element: <Command /> },
      { path: "/memory", element: <Memory /> },
      { path: "/skills", element: <Skills /> },
      { path: "/tasks", element: <Tasks /> },
      { path: "/automations", element: <Automations /> },
      { path: "/activity", element: <ActivityPage /> },
      { path: "/settings", element: <Settings /> },
      { path: "*", element: <PageHead title="Not found" sub="That page does not exist." /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <MotionConfig reducedMotion="user">
      <AssistantProvider>
        <RouterProvider router={router} />
      </AssistantProvider>
    </MotionConfig>
  </React.StrictMode>,
);
