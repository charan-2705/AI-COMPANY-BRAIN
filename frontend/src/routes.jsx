import { lazy, Suspense } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import PrivateRoute from "./components/PrivateRoute";

function page(path, Page, restricted = false, adminOnly = false) {
  const content = (
    <Suspense fallback={<p className="route-status" role="status">Loading page...</p>}>
      <Page />
    </Suspense>
  );
  return {
    path,
    element: restricted ? <PrivateRoute adminOnly={adminOnly}>{content}</PrivateRoute> : content,
    errorElement: (
      <main className="route-status" role="alert">
        <p>Could not open this page. Check your connection and try again.</p>
        <button onClick={() => window.location.reload()}>Reload page</button>
      </main>
    ),
  };
}

export const router = createBrowserRouter([
  page("/login", lazy(() => import("./pages/Login"))),
  page("/register", lazy(() => import("./pages/Register"))),
  page("/dashboard", lazy(() => import("./pages/Dashboard")), true),
  page("/upload", lazy(() => import("./pages/Upload")), true, true),
  page("/chat", lazy(() => import("./pages/Chat")), true),
  page("/documents", lazy(() => import("./pages/Documents")), true),
  { path: "*", element: <Navigate to="/login" replace /> },
]);
