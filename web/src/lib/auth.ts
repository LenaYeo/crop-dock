import { apiFetch } from "./api";

interface StoreInfo {
  id: number;
  store_code: string;
  store_name: string;
}

export interface AuthUser {
  id: number;
  username: string;
  name: string;
  role: string;
  store: StoreInfo;
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  user: AuthUser;
}

export function getAccessToken(): string | null {
  return typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem("access_token", access);
  localStorage.setItem("refresh_token", refresh);
}

export function clearTokens(): void {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export async function login(storeCode: string, username: string, password: string): Promise<AuthUser> {
  const data = await apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    json: { store_code: storeCode, username, password },
  });
  setTokens(data.access_token, data.refresh_token);
  return data.user;
}

export async function fetchMe(): Promise<AuthUser> {
  return apiFetch<AuthUser>("/auth/me");
}

export function logout(): void {
  clearTokens();
  window.location.href = "/login";
}
