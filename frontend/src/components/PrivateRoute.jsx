import { Navigate } from "react-router-dom";

export default function PrivateRoute({ children, adminOnly = false }) {
  if (!localStorage.getItem("token")) return <Navigate to="/login" replace />;
  if (adminOnly && localStorage.getItem("role") !== "admin") {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}
