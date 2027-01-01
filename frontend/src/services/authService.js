import axios from "axios";

import { API_BASE_URL } from "./api";

export const loginUser = async (data) => {
  return await axios.post(`${API_BASE_URL}/api/auth/login`, data);
};

export const registerUser = async (data) => {
  return await axios.post(`${API_BASE_URL}/api/auth/register`, data);
};
