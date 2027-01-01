import { createBrowserRouter, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Upload from "./pages/Upload";
import Chat from "./pages/Chat";
import Documents from "./pages/Documents";

import PrivateRoute from "./components/PrivateRoute";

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
