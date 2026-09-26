import axios, { AxiosInstance } from "axios";

const isServer = typeof window === "undefined";

function createApiInstance(baseURL: string, _tokenKey: string, options?: { workspaceHeader?: boolean }): AxiosInstance {
  const instance: AxiosInstance = axios.create({
    baseURL,
    timeout: 15000,
    withCredentials: true,
  });

  instance.interceptors.request.use(
    (config) => {
      if (!isServer) {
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
