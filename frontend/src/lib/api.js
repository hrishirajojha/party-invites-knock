import axios from "axios";

export const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const api = axios.create({ baseURL: `${BACKEND_URL}/api` });

export const artUrl = (path) => (path ? `${BACKEND_URL}${path}` : null);

export const FAILED = "That didn't work. Try again.";
// only our own plain-words messages reach the screen; never a status code or a technical message
const SHOWN = new Set([400, 401, 403, 409, 413, 422, 429]);
const TECH = /status code|not found|not available|method not allowed|server error|unprocessable|gateway|timeout|network|exception|traceback|configured|failed to/i;
export const errorText = (e) => {
  const d = e?.response?.data?.detail;
  return SHOWN.has(e?.response?.status) && typeof d === "string" && d.trim() && !TECH.test(d) ? d : FAILED;
};
