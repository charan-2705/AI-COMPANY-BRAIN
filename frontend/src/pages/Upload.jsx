import { useEffect, useRef, useState } from "react";
import {
  Box,
  Button,
  Card,
  Typography,
  LinearProgress,
  Stack,
  Chip,
} from "@mui/material";
import CloudUploadOutlinedIcon from "@mui/icons-material/CloudUploadOutlined";
import InsertDriveFileOutlinedIcon from "@mui/icons-material/InsertDriveFileOutlined";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";

import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";
import { uploadDocument } from "../services/uploadService";
import api from "../services/api";

function Upload() {
  const [selectedFile, setSelectedFile] = useState(null);
  const picker = useRef(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [listState, setListState] = useState("loading");
  const [files, setFiles] = useState([]);

  const fetchDocuments = async () => {
    try {
      const response = await api.get("/api/documents/");
      setListState("ready");
      setFiles(
        response.data.map((doc) => ({
          name: doc.filename,
          size: "Uploaded",
          progress: 100,
          status: doc.status,
        }))
      );
    } catch {
      setListState("error");
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleFileChange = (event) => {
    const file = event.target.files[0];
    if (!file) return;
    setSelectedFile(file);
    event.target.value = "";
    setNotice("");
  };

  const handleUpload = async () => {
    if (!selectedFile || busy) return;
    setBusy(true);
    setNotice("Uploading and indexing...");
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      await uploadDocument(formData);

      setNotice("File uploaded successfully.");
      setSelectedFile(null);
      await fetchDocuments();
    } catch (error) {
      const message = error.response?.data?.detail;
      setNotice(typeof message === "string" ? message : "Upload failed. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ minHeight: "100vh", background: "#F8FAFC", color: "#0F172A" }}>
      <Navbar />

      <Box sx={{ display: "flex", width: "100%" }}>
        <Sidebar />

        <Box component="main" sx={{ flex: 1, p: { xs: 3, md: 5 }, maxWidth: "1000px", margin: "0 auto" }}>
          <Box mb={4}>
            <Typography variant="h4" fontWeight="800">
              Upload Documents
            </Typography>
            <Typography sx={{ color: "#64748B", mt: 0.5, fontSize: "14px", fontWeight: 500 }}>
              Upload company documents for secure local AI processing.
            </Typography>
          </Box>

          <Card
            elevation={0}
            sx={{
              p: { xs: 2, md: 6 },
              borderRadius: "16px",
              textAlign: "center",
              border: "2px dashed #E2E8F0",
              background: "#FFFFFF",
            }}
          >
            <CloudUploadOutlinedIcon sx={{ fontSize: 56, color: "#64748B" }} />

            <Typography variant="h6" fontWeight="700" mt={2}>
              Browse and upload files
            </Typography>

            <Typography sx={{ color: "#64748B", fontSize: "13px", mt: 0.5 }}>
              PDF, DOCX or UTF-8 TXT · up to 10 MiB
            </Typography>

            {selectedFile && (
              <Typography sx={{ mt: 2, fontWeight: 600 }}>
                Selected: {selectedFile.name}
              </Typography>
            )}

            <Button disabled={busy} onClick={() => picker.current.click()} variant="outlined" sx={{ mt: 3, borderRadius: "10px", textTransform: "none" }}>
              Browse Local System
            </Button>
            <input ref={picker} hidden type="file" accept=".pdf,.docx,.txt" onChange={handleFileChange} />

            <Button variant="contained" disabled={busy || !selectedFile} onClick={handleUpload} sx={{ mt: 3, ml: 2, borderRadius: "10px", textTransform: "none" }}>
              Upload
            </Button>
            <Typography role="status">{notice}</Typography>
          </Card>

          <Card elevation={0} sx={{ mt: 4, p: 3, borderRadius: "16px", background: "#FFFFFF" }}>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
              <Typography variant="h6" fontWeight="700">
                Uploaded Files
              </Typography>
              <Chip label={`${files.length} files`} size="small" />
            </Box>

            {listState === "error" ? (
              <div role="alert">Could not load files. <Button onClick={fetchDocuments}>Retry</Button></div>
            ) : listState === "loading" ? (
              <Typography role="status">Loading files...</Typography>
            ) : files.length === 0 ? (
              <Typography sx={{ color: "#64748B", textAlign: "center", py: 4 }}>
                No files uploaded yet.
              </Typography>
            ) : (
              <Stack spacing={2.5}>
                {files.map((file, idx) => (
                  <Box key={idx} sx={{ p: 2, borderRadius: "12px", background: "#F8FAFC" }}>
                    <Box display="flex" alignItems="center" justifyContent="space-between">
                      <Stack direction="row" spacing={1.5} alignItems="center">
                        <InsertDriveFileOutlinedIcon sx={{ fontSize: 22 }} />
                        <Box>
                          <Typography sx={{ fontSize: "14px", fontWeight: 600 }}>
                            {file.name}
                          </Typography>
                          <Typography sx={{ fontSize: "12px", color: "#64748B" }}>
                            {file.status}
                          </Typography>
                        </Box>
                      </Stack>

                      <CheckCircleRoundedIcon sx={{ color: "#10B981", fontSize: 18 }} />
                    </Box>

                    <Box sx={{ mt: 1.5 }}>
                      <LinearProgress aria-label="Upload complete" variant="determinate" value={100} />
                    </Box>
                  </Box>
                ))}
              </Stack>
            )}
          </Card>
        </Box>
      </Box>
    </Box>
  );
}

export default Upload;
