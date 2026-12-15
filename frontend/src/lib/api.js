import axios from "axios";

export const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const api = axios.create({ baseURL: `${BACKEND_URL}/api` });

export const artUrl = (path) => (path ? `${BACKEND_URL}${path}` : null);

export const errorText = (e) => e?.response?.data?.detail || e?.message || "Something went wrong";
