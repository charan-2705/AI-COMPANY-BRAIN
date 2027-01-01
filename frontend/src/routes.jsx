import { createBrowserRouter, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Upload from "./pages/Upload";
import Chat from "./pages/Chat";
import Documents from "./pages/Documents";

// Protected Route
const PrivateRoute = ({ children, adminOnly = false }) => {
  const token = localStorage.getItem("token");

  if (!token) return <Navigate to="/login" replace />;
  if (adminOnly && localStorage.getItem("role") !== "admin") {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
};

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Navigate to="/login" replace />,
  },

  {
    path: "/login",
    element: <Login />,
  },

  // ✅ ADD THIS ROUTE
  {
    path: "/register",
    element: <Register />,
  },

  {
    path: "/dashboard",
    element: (
      <PrivateRoute>
        <Dashboard />
      </PrivateRoute>
    ),
  },

  {
    path: "/upload",
    element: (
      <PrivateRoute adminOnly>
        <Upload />
      </PrivateRoute>
    ),
  },

  {
    path: "/chat",
    element: (
      <PrivateRoute>
        <Chat />
      </PrivateRoute>
    ),
  },

  {
    path: "/documents",
    element: (
      <PrivateRoute>
        <Documents />
      </PrivateRoute>
    ),
  },

  {
    path: "*",
    element: <Navigate to="/login" replace />,
  },
  

]);
