import { create } from "zustand";

export interface Workspace {
  id: string;
  name: string;
  role: string;
}

interface GeneralState {
  workspaces: Workspace[];
  currentWorkspace: Workspace | null;
  sidebarOpen: boolean;
  setWorkspaces: (workspaces: Workspace[]) => void;
  setCurrentWorkspace: (workspace: Workspace | null) => void;
  setSidebarOpen: (open: boolean) => void;
  toggleSidebar: () => void;
}

export const useGeneralStore = create<GeneralState>((set) => ({
  workspaces: [],
  currentWorkspace: null,
  sidebarOpen: true,
  setWorkspaces: (workspaces) => set({ workspaces }),
  setCurrentWorkspace: (currentWorkspace) => {
    if (typeof window !== "undefined") {
      if (currentWorkspace?.id) {
        localStorage.setItem("current_workspace_id", currentWorkspace.id);
      } else {
        localStorage.removeItem("current_workspace_id");
      }
    }
    set({ currentWorkspace });
  },
  setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
}));
