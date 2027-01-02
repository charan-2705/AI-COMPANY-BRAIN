import { useEffect, useState } from "react";
import {
  Alert, Button, Box,
  Card,
  Typography,
  Stack,
  IconButton,
  Chip,
  Tooltip,
} from "@mui/material";
import InsertDriveFileOutlinedIcon from "@mui/icons-material/InsertDriveFileOutlined";
import DeleteOutlineOutlinedIcon from "@mui/icons-material/DeleteOutlineOutlined";
import VerifiedUserOutlinedIcon from "@mui/icons-material/VerifiedUserOutlined";

import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";
import api from "../services/api";

function Documents() {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState(false);

  const fetchDocuments = async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/api/documents/");
      setDocuments(response.data);
    } catch {
      setError("Could not load documents.");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Delete this document?")) return;

    try {
      setDeleting(true);
      const { data } = await api.delete(`/api/documents/${id}`);
      if (data.cleanup_pending) alert(data.message);
      await fetchDocuments();
    } catch {
      setError("Could not delete the document. Refresh to check its status.");
    } finally {
      setDeleting(false);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  return (
    <Box sx={{ minHeight: "100vh", background: "#F8FAFC", color: "#0F172A" }}>
      <Navbar />

      <Box sx={{ display: "flex", width: "100%" }}>
        <Sidebar />

        <Box component="main" sx={{ flex: 1, p: { xs: 3, md: 5 }, maxWidth: "1200px", margin: "0 auto" }}>
          <Box mb={4}>
            <Typography variant="h4" fontWeight="800">
              Documents Base
            </Typography>

            <Typography sx={{ color: "#64748B", mt: 0.5, fontSize: "14px", fontWeight: 500 }}>
              Review documents used by the AI knowledge base.
            </Typography>
          </Box>

          {error ? (
            <Alert severity="error" action={<Button onClick={fetchDocuments}>Refresh</Button>}>{error}</Alert>
          ) : loading ? (
            <Typography role="status" sx={{ color: "#64748B" }}>Loading documents...</Typography>
          ) : documents.length === 0 ? (
            <Card sx={{ p: 5, textAlign: "center", borderRadius: "14px" }}>
              <Typography sx={{ color: "#64748B", fontWeight: 600 }}>
                No documents uploaded yet.
              </Typography>
            </Card>
          ) : (
            <Stack spacing={2}>
              {documents.map((doc) => (
                <Card
                  key={doc.id}
                  sx={{
                    borderRadius: "14px",
                    background: "#FFFFFF",
                    border: "1px solid rgba(0,0,0,0.05)",
                    boxShadow: "0 2px 4px rgba(0,0,0,0.01)",
                  }}
                >
                  <Box
                    sx={{
                      p: 2.5, flexWrap: "wrap",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 2,
                    }}
                  >
                    <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
                      <Box
                        sx={{
                          p: 1.5,
                          borderRadius: "12px",
                          background: "rgba(79,70,229,0.06)",
                          color: "#4F46E5",
                          display: "flex",
                        }}
                      >
                        <InsertDriveFileOutlinedIcon />
                      </Box>

                      <Box>
                        <Typography sx={{ fontWeight: 700, color: "#1E293B", fontSize: "15px" }}>
                          {doc.filename}
                        </Typography>

                        <Typography sx={{ color: "#64748B", fontSize: "12px", mt: 0.4 }}>
                          Document #{doc.id}
                        </Typography>
                      </Box>
                    </Box>

                    <Stack direction="row" spacing={2} alignItems="center">
                      <Chip
                        icon={<VerifiedUserOutlinedIcon sx={{ fontSize: "14px !important" }} />}
                        label={doc.status}
                        sx={{
                          fontWeight: 600,
                          fontSize: "12px",
                          borderRadius: "8px",
                          bgcolor: "rgba(16,185,129,0.08)",
                          color: "#10B981",
                          border: "1px solid rgba(16,185,129,0.15)",
                          "& .MuiChip-icon": { color: "inherit" },
                        }}
                      />

                      {localStorage.getItem("role") === "admin" && <Tooltip title="Delete Document" arrow>
                        <IconButton
                          disabled={deleting}
                          aria-label={`Delete ${doc.filename}`}
                          onClick={() => handleDelete(doc.id)}
                          sx={{
                            color: "#64748B",
                            border: "1px solid rgba(0,0,0,0.06)",
                            borderRadius: "10px",
                            "&:hover": {
                              color: "#EF4444",
                              background: "rgba(239,68,68,0.05)",
                              borderColor: "rgba(239,68,68,0.15)",
                            },
                          }}
                        >
                          <DeleteOutlineOutlinedIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>}
                    </Stack>
                  </Box>
                </Card>
              ))}
            </Stack>
          )}
        </Box>
      </Box>
    </Box>
  );
}

export default Documents;
