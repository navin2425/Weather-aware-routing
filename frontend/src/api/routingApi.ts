import axios from "axios";
import type {
  ApiErrorPayload,
  RouteAnalyzeRequest,
  RouteAnalyzeResponse,
} from "../types/routing";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.toString().replace(/\/+$/, "") ||
  "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

export class RoutingApiError extends Error {
  code: string;

  constructor(message: string, code = "API_ERROR") {
    super(message);
    this.name = "RoutingApiError";
    this.code = code;
  }
}

export async function analyzeRoutes(
  payload: RouteAnalyzeRequest,
): Promise<RouteAnalyzeResponse> {
  try {
    const response = await apiClient.post<RouteAnalyzeResponse>(
      "/api/routes/analyze/",
      payload,
    );
    return response.data;
  } catch (err) {
    if (axios.isAxiosError<ApiErrorPayload>(err)) {
      const apiErr = err.response?.data?.error;
      if (apiErr?.message) {
        throw new RoutingApiError(apiErr.message, apiErr.code || "API_ERROR");
      }
      if (err.code === "ECONNABORTED") {
        throw new RoutingApiError(
          "The route analysis request timed out. Please try again.",
          "API_TIMEOUT",
        );
      }
      if (!err.response) {
        throw new RoutingApiError(
          "Unable to reach the routing backend server. Ensure the Django API is running.",
          "NETWORK_ERROR",
        );
      }
    }
    throw new RoutingApiError(
      "An unexpected error occurred while analyzing routes.",
      "UNKNOWN_ERROR",
    );
  }
}

export async function checkBackendHealth(): Promise<{ status: string }> {
  const response = await apiClient.get<{ status: string }>("/api/health/");
  return response.data;
}
