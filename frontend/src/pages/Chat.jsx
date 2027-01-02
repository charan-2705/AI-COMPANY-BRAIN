import { useEffect, useState } from "react";
import {
  Box,
  Button,
  MenuItem,
  Card,
  Stack,
  TextField,
  IconButton,
  Typography,
  Avatar,
  InputAdornment,
} from "@mui/material";

import SendRoundedIcon from "@mui/icons-material/SendRounded";
import SmartToyOutlinedIcon from "@mui/icons-material/SmartToyOutlined";
import PersonOutlineOutlinedIcon from "@mui/icons-material/PersonOutlineOutlined";
import AttachFileOutlinedIcon from "@mui/icons-material/AttachFileOutlined";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";

import { sendMessage, listChats, loadChat } from "../services/chatService";
import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";

function Chat() {
  const [messages, setMessages] = useState([
    {
      id: 1,
      sender: "ai",
      text: "Hey, how can I help you?",
    },
  ]);

  const [input, setInput] = useState("");
  const [pending, setPending] = useState(false);
  const [chats, setChats] = useState([]);
  const [active, setActive] = useState("");
  const [warning, setWarning] = useState("");

  useEffect(() => {
    let live = true;
    listChats().then(({ data }) => {
      if (live) setChats((current) => [
        ...current, ...data.filter((item) => !current.some(
          (c) => c.conversation_id === item.conversation_id)),
      ]);
    }).catch(() => {
      if (live) setWarning("Could not load conversation history.");
    });
    const reset = (event) => {
      if (!event.key || event.key === "token") window.location.reload();
    };
    window.addEventListener("storage", reset);
    return () => {
      live = false;
      window.removeEventListener("storage", reset);
    };
  }, []);

  const openChat = async (id) => {
    setWarning("");
    setPending(true);
    try {
      const turns = id ? (await loadChat(id)).data : [];
      setMessages(turns.flatMap((turn, i) => [
        { id: 2 * i, sender: "user", text: turn.question },
        { id: 2 * i + 1, sender: "ai", text: turn.answer, citations: turn.citations },
      ]));
      setActive(id);
      setInput("");
    } catch {
      setWarning("Could not open that conversation.");
    } finally {
      setPending(false);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();

    if (pending || !input.trim()) return;
    setPending(true);

    const userText = input;

    setMessages((prev) => [
      ...prev,
      {
        id: Date.now(),
        sender: "user",
        text: userText,
      },
    ]);

    setInput("");

    try {
      const response = await sendMessage(userText, active);
      const id = response.data.conversation_id;
      setActive(id);
      setChats((old) => [
        { conversation_id: id, title: userText.trim().slice(0, 80) },
        ...old.filter((item) => item.conversation_id !== id),
      ]);

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: "ai",
          text: response.data.answer,
          citations: response.data.citations ?? (response.data.source
            ? [{ filename: response.data.source }] : []),
        },
      ]);
    } catch (error) {
      const status = error.response?.status;
      const detail = error.response?.data?.detail;
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: "ai",
          text: [409, 502, 503, 504].includes(status) && typeof detail === "string"
            ? detail
            : "Sorry, I could not get a response from the server.",
        },
      ]);
    } finally {
      setPending(false);
    }
  };

  return (
    <Box sx={{ minHeight: "100vh", background: "#F8FAFC", color: "#0F172A", display: "flex", flexDirection: "column" }}>
      <Navbar />

      <Box sx={{ display: "flex", flex: 1, width: "100%" }}>
        <Sidebar />

        <Box sx={{ flex: 1, display: "flex", flexDirection: "column", height: "calc(100vh - 64px)" }}>
          {/* Professional Minimal Header Section */}
          <Box sx={{ px: 4, py: 2, background: "#FFFFFF", borderBottom: "1px solid #E2E8F0" }}>
            <Stack direction="row" spacing={2} alignItems="center">
              <Box sx={{ display: "flex", alignItems: "center", justifyContent: "center", width: 32, height: 32, borderRadius: "6px", background: "#F1F5F9", border: "1px solid #E2E8F0" }}>
                <AutoAwesomeIcon sx={{ fontSize: 16, color: "#475569" }} />
              </Box>
              <Box>
                <Typography variant="subtitle2" sx={{ fontWeight: "600", color: "#0F172A", letterSpacing: "-0.01em" }}>
                  Document chat
                </Typography>
                <Typography variant="caption" sx={{ color: "#64748B", fontWeight: 500, display: "flex", alignItems: "center", gap: 1 }}>
                  <Box component="span" sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: "#10B981", display: "inline-block" }} />
                  <span role="status">{pending ? "Searching documents and generating a local answer…" : "Ask about your uploaded documents"}</span>
                </Typography>
              </Box>
              <TextField select size="small" label="Conversation" value={active}
                disabled={pending} onChange={(event) => openChat(event.target.value)}
                sx={{ width: 240, maxWidth: "40%" }}>
                <MenuItem value="">New chat</MenuItem>
                {chats.map(({ conversation_id: id, title }) => (
                  <MenuItem key={id} value={id}>{title}</MenuItem>
                ))}
              </TextField>
              <Button disabled={pending} onClick={() => openChat("")}>New chat</Button>
            </Stack>
            {warning && <Typography role="alert" color="error">{warning}</Typography>}
          </Box>

          {/* Structured Corporate Message Board Layout */}
          <Box sx={{ flex: 1, overflowY: "auto", px: 4, py: 4, display: "flex", flexDirection: "column", gap: 3, background: "#F8FAFC" }}>
            {messages.map((msg) => {
              const isAI = msg.sender === "ai";

              return (
                <Stack
                  key={msg.id}
                  direction="row"
                  spacing={2}
                  alignItems="flex-start"
                  sx={{
                    maxWidth: "850px",
                    alignSelf: isAI ? "flex-start" : "flex-end",
                    flexDirection: isAI ? "row" : "row-reverse",
                    width: "100%",
                  }}
                >
                  <Avatar
                    sx={{
                      background: isAI ? "#FFFFFF" : "#475569",
                      color: isAI ? "#475569" : "#FFFFFF",
                      width: 34,
                      height: 34,
                      fontSize: "14px",
                      border: "1px solid #E2E8F0"
                    }}
                  >
                    {isAI ? <SmartToyOutlinedIcon sx={{ fontSize: 18 }} /> : <PersonOutlineOutlinedIcon sx={{ fontSize: 18 }} />}
                  </Avatar>

                  <Card
                    elevation={0}
                    sx={{
                      p: 2,
                      px: 2.5,
                      borderRadius: "8px",
                      background: isAI ? "#FFFFFF" : "#1E293B",
                      color: isAI ? "#334155" : "#FFFFFF",
                      whiteSpace: "pre-line",
                      border: isAI ? "1px solid #E2E8F0" : "1px solid #0F172A",
                      maxWidth: "calc(100% - 50px)",
                      boxShadow: isAI ? "0 1px 2px 0 rgba(0, 0, 0, 0.05)" : "none"
                    }}
                  >
                    <Typography sx={{ fontSize: "14px", lineHeight: 1.55, fontWeight: isAI ? 400 : 500 }}>
                      {msg.text}
                    </Typography>
                    {msg.citations?.map((citation, index) => (
                      <Box key={index} sx={{ mt: 1.5, pl: 1.5, borderLeft: "3px solid #A5B4FC", overflowWrap: "anywhere" }}>
                        <Typography variant="caption" sx={{ fontWeight: 700, color: "#3730A3" }}>
                          {citation.filename}
                          {citation.page && ` · Page ${citation.page}`}
                          {citation.chunk && ` · Chunk ${citation.chunk}`}
                        </Typography>
                        {citation.excerpt && (
                          <Typography component="blockquote" sx={{ m: 0, mt: 0.5, color: "#475569", fontSize: 13 }}>
                            “{citation.excerpt}”
                          </Typography>
                        )}
                      </Box>
                    ))}
                  </Card>
                </Stack>
              );
            })}
          </Box>

          {/* Clean Executive Console Input Bar */}
          <Box component="form" onSubmit={handleSendMessage} sx={{ p: 3, background: "#FFFFFF", borderTop: "1px solid #E2E8F0" }}>
            <Box sx={{ maxWidth: "900px", margin: "0 auto" }}>
              <TextField
                fullWidth
                placeholder="Ask anything from your uploaded documents..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                sx={{
                  "& .MuiOutlinedInput-root": {
                    backgroundColor: "#FFFFFF",
                    borderRadius: "8px",
                    transition: "all 0.15s ease-in-out",
                    paddingLeft: "6px",
                    paddingRight: "6px",
                    "& fieldset": {
                      borderColor: "#E2E8F0",
                    },
                    "&:hover fieldset": {
                      borderColor: "#CBD5E1",
                    },
                    "&.Mui-focused fieldset": {
                      borderColor: "#0F172A",
                      borderWidth: "1px"
                    },
                  },
                }}
                slotProps={{ input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <IconButton size="small" sx={{ color: "#94A3B8", borderRadius: "6px", "&:hover": { color: "#475569", background: "#F1F5F9" } }}>
                        <AttachFileOutlinedIcon sx={{ fontSize: 18 }} />
                      </IconButton>
                    </InputAdornment>
                  ),
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton 
                        type="submit" 
                        aria-label="Send question"
                        disabled={pending || !input.trim()}
                        sx={{ 
                          bgcolor: input.trim() ? "#0F172A" : "transparent", 
                          color: input.trim() ? "#FFFFFF" : "#CBD5E1",
                          borderRadius: "6px",
                          p: "8px",
                          transition: "all 0.15s ease",
                          "&:hover": { 
                            bgcolor: input.trim() ? "#1E293B" : "transparent",
                          },
                          "&.Mui-disabled": {
                            color: "#E2E8F0",
                            background: "transparent"
                          }
                        }}
                      >
                        <SendRoundedIcon sx={{ fontSize: 15 }} />
                      </IconButton>
                    </InputAdornment>
                  ),
                } }}
              />
            </Box>
          </Box>
        </Box>
      </Box>
    </Box>
  );
}

export default Chat;
