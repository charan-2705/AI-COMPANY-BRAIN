import { useEffect, useState } from "react";
import api from "../services/api";
import {
  Alert, Button, MenuItem, TextField, Box,
  Card,
  CardContent,
  Grid,
  Typography,
  Stack,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Chip,
} from "@mui/material";

import DescriptionIcon from "@mui/icons-material/Description";
import ChatBubbleIcon from "@mui/icons-material/ChatBubble";
import TimerIcon from "@mui/icons-material/Timer";
import GroupIcon from "@mui/icons-material/Group";

import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";

function Dashboard() {
  const username = localStorage.getItem("username") || "User";
  const [stats, setStats] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  async function refresh(signal) {
    setBusy(true);
    setError("");
    setAccounts([]);
    try {
      const { data } = await api.get("/api/dashboard/", { signal });
      setStats(data);
      if (data.admin) {
        const users = await api.get("/api/dashboard/users", { signal });
        setAccounts(users.data);
      }
    } catch {
      if (!signal?.aborted) {
        setStats(null);
        setError("Could not load dashboard. Check your access and try again.");
      }
    } finally {
      if (!signal?.aborted) setBusy(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    refresh(controller.signal);
    return () => controller.abort();
  }, []);

  async function changeRole(account, role) {
    if (!window.confirm(`Change access for ${account.email} from ${account.role} to ${role}?`)) return;
    setBusy(true);
    try {
      await api.patch(`/api/dashboard/users/${account.id}`, { role });
    } catch {
      setError("Access update failed. Refresh to check current permissions.");
      setAccounts([]);
      setBusy(false);
      return;
    }
    await refresh();
  }

  const scope = stats?.admin ? "Workspace" : "Personal";
  const cards = [
    { title: "Documents", value: stats?.documents, icon: <DescriptionIcon />, trend: "Registered documents" },
    { title: "Approved users", value: stats?.users, icon: <GroupIcon />, trend: "Admins and employees" },
    { title: "Completed queries", value: stats?.queries, icon: <ChatBubbleIcon />, trend: scope + " history" },
    { title: "Average response", icon: <TimerIcon />,
      value: stats?.average_ms == null ? null : stats.average_ms + " ms",
      trend: stats ? `${scope} · ${stats.measured} timed responses` : "" },
  ];
  const activities = stats?.recent ?? [];
  return (
    <Box sx={{ minHeight: "100vh", background: "#F8FAFC", color: "#0F172A", display: "flex", flexDirection: "column" }}>
      <Navbar />

      <Box sx={{ display: "flex", flex: 1, width: "100%" }}>
        <Sidebar />

        <Box component="main" sx={{ flex: 1, p: { xs: 2, md: 5 }, maxWidth: "1600px", margin: "0 auto", width: "100%" }}>
          
          {/* Header Dashboard Block */}
          <Box mb={4.5}>
            <Typography variant="h5" sx={{ fontWeight: "700", color: "#0F172A", letterSpacing: "-0.02em" }}>
              Welcome, {username} 👋
            </Typography>
            <Typography sx={{ color: "#64748B", mt: 0.5, fontSize: "13.5px", fontWeight: 500 }}>
              Review document totals and recent query performance.
            </Typography>
          </Box>

          <Button disabled={busy} onClick={() => refresh()} sx={{ mb: 2 }}>
            {busy ? "Loading…" : "Refresh dashboard"}
          </Button>
          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
          <Grid container spacing={3} mb={4.5}>
            {cards.map((card, index) => (
              <Grid size={{ xs: 12, sm: 6, md: 3 }} key={index}>
                <Card
                  elevation={0}
                  sx={{
                    borderRadius: "8px",
                    background: "#FFFFFF",
                    border: "1px solid #E2E8F0",
                    boxShadow: "0 1px 2px 0 rgba(0, 0, 0, 0.04)",
                    transition: "all 0.15s ease-in-out",
                    "&:hover": {
                      borderColor: "#CBD5E1",
                      boxShadow: "0 4px 12px 0 rgba(0, 0, 0, 0.02)"
                    }
                  }}
                >
                  <CardContent sx={{ p: 3, "&:last-child": { pb: 3 } }}>
                    <Stack direction="row" justifyContent="space-between" alignItems="center">
                      <Typography sx={{ color: "#64748B", fontSize: "13px", fontWeight: "600", letterSpacing: "0.01em" }}>
                        {card.title}
                      </Typography>

                      <Box
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          width: 32,
                          height: 32,
                          borderRadius: "6px",
                          background: "#F1F5F9",
                          border: "1px solid #E2E8F0"
                        }}
                      >
                        {card.icon}
                      </Box>
                    </Stack>

                    <Typography variant="h4" sx={{ fontWeight: "700", color: "#0F172A", mt: 2, mb: 0.5, letterSpacing: "-0.02em" }}>
                      {card.value ?? "—"}
                    </Typography>

                    <Typography sx={{ color: "#64748B", fontSize: "12px", fontWeight: 500 }}>
                      {card.trend}
                    </Typography>
                  </CardContent>
                </Card>
              </Grid>
            ))}
          </Grid>

          {/* Activity Section Layout */}
          <Card
            elevation={0}
            sx={{
              p: 3,
              borderRadius: "8px",
              background: "#FFFFFF",
              border: "1px solid #E2E8F0",
              boxShadow: "0 1px 2px 0 rgba(0, 0, 0, 0.04)",
            }}
          >
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
              <Typography variant="subtitle1" sx={{ fontWeight: "700", color: "#0F172A" }}>
                {stats?.admin ? "Recent workspace queries" : "Your recent queries"}
              </Typography>
              <Chip label="Last 5 timed responses" size="small" />
            </Box>
            {stats && !activities.length && <Typography>No timed responses yet.</Typography>}
            <List disablePadding>
              {activities.map((activity, i) => (
                <ListItem key={i} divider>
                  <ListItemIcon><ChatBubbleIcon /></ListItemIcon>
                  <ListItemText primary="Query completed"
                    secondary={new Date(activity.completed).toLocaleString()} />
                  <Chip label={activity.ms + " ms"} />
                </ListItem>
              ))}
            </List>
          </Card>
          {stats?.admin && (
            <Card variant="outlined" sx={{ mt: 3, p: 3 }}>
              <Typography variant="h6">Account access</Typography>
              <Typography color="text.secondary">
                Verify identity before approving access. Pending accounts cannot sign in.
              </Typography>
              <List>
                {accounts.map((account) => (
                  <ListItem key={account.id} divider disableGutters sx={{ gap: 2, flexWrap: "wrap" }}>
                    <ListItemText primary={account.name} secondary={account.email}
                      sx={{ overflowWrap: "anywhere" }} />
                    {account.self ? <Chip label="You · Admin" /> : (
                      <TextField select size="small" label="Access" sx={{ minWidth: 180 }}
                        disabled={busy} value={account.role}
                        onChange={(event) => changeRole(account, event.target.value)}>
                        <MenuItem value="pending">Pending / suspended</MenuItem>
                        <MenuItem value="employee">Employee</MenuItem>
                        <MenuItem value="admin">Admin</MenuItem>
                      </TextField>
                    )}
                  </ListItem>
                ))}
              </List>
            </Card>
          )}
        </Box>
      </Box>
    </Box>
  );
}

export default Dashboard;
