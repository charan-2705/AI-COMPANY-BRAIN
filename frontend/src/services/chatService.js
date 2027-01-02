import api from "./api";

export const listChats = () => api.get("/api/chat/conversations");
export const loadChat = (id) => api.get("/api/chat/conversations/" + id);

export const sendMessage = async (question, conversationId) => {
  return await api.post("/api/chat/", {
    question,
    conversation_id: conversationId || null,
  });
};
