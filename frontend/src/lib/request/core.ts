import axios, { AxiosInstance } from "axios";

const isServer = typeof window === "undefined";

function createApiInstance(baseURL: string, tokenKey: string, options?: { workspaceHeader?: boolean }): AxiosInstance {
  const instance: AxiosInstance = axios.create({
    baseURL,
    timeout: 15000,
    withCredentials: true,
  });

  instance.interceptors.request.use(
    (config) => {
      if (!isServer) {
        const token = localStorage.getItem(tokenKey);
        if (token && !token.startsWith("mock_")) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        if (options?.workspaceHeader) {
          const workspaceId = localStorage.getItem("current_workspace_id");
          if (workspaceId) {
            config.headers["X-Workspace-Id"] = workspaceId;
          }
        }
      }
      return config;
    },
    (error) => Promise.reject(error)
  );

  instance.interceptors.response.use(
    (response) => response,
    (error) => {
      if (error.response?.status === 401 && !isServer) {
        localStorage.removeItem(tokenKey);
        if (window.location.pathname !== "/login") {
          window.location.href = "/login";
        }
      }
      return Promise.reject(error);
    }
  );

  return instance;
}

export { createApiInstance, isServer };
