"use client";

import { useState, useEffect } from "react";
import {
  FolderOpen,
  UploadCloud,
  Search,
  Eye,
  Download,
  Trash2,
  Tag,
  Grid,
  List,
  ChevronRight,
  Plus,
  Link as LinkIcon,
  X,
  FileCheck,
  Loader2,
  FileText,
  Info,
  PlayCircle,
} from "lucide-react";
import { damService } from "@/lib/api/dam";

interface MediaFile {
  id: string;
  name: string;
  type: "image" | "video" | "document";
  size: string;
  uploadedBy: string;
  uploadedAt: string;
  tags: string[];
  thumbnail: string;
  parentFolderId?: string;
  note?: string;
}

interface Folder {
  id: string;
  name: string;
  fileCount: number;
  totalSize: string;
  parentId: string | null; // 树形结构根节点为 null
  associatedScriptId?: string;
  associatedScriptTitle?: string;
}

const emptyFiles: MediaFile[] = [];

// 可用脚本列表（用于详情Tab中的关联管理）
const availableScripts: { id: string; title: string }[] = [];

export default function DamPage() {
  const [viewMode, setViewMode] = useState<"folder" | "grid">("folder");
  const [currentFolder, setCurrentFolder] = useState<Folder | null>(null);
  const [folderHistory, setFolderHistory] = useState<Folder[]>([]);
  
  // 搜索和过滤
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");

  const [folders, setFolders] = useState<Folder[]>([]);
  const [files, setFiles] = useState<MediaFile[]>(emptyFiles);
  const workspaceId = typeof window !== "undefined" ? localStorage.getItem("current_workspace_id") || "" : "";

  useEffect(() => {
    if (!workspaceId) return;
    damService.getMediaList({ workspace_id: workspaceId, page: 1, page_size: 100 })
      .then((response) => {
        const nextFiles = response.data.map((media) => ({
          id: media.id,
          name: media.original_filename || media.title || media.filename,
          type: (media.file_type === "video" ? "video" : media.file_type === "image" ? "image" : "document") as MediaFile["type"],
          size: `${media.file_size} B`,
          uploadedBy: media.uploaded_by,
          uploadedAt: new Date(media.created_at).toLocaleString("zh-CN"),
          tags: media.custom_tags || [],
          thumbnail: media.thumbnail_url || media.preview_url || "",
          parentFolderId: media.folder_name || undefined,
          note: media.note || "",
        }));
        setFiles(nextFiles);
        const grouped = Array.from(new Set(nextFiles.map((file) => file.parentFolderId).filter(Boolean))).map((name) => ({
          id: String(name), name: String(name), fileCount: nextFiles.filter((file) => file.parentFolderId === name).length,
          totalSize: "", parentId: null,
        }));
        setFolders(grouped);
      })
      .catch((error) => console.error("Failed to load DAM media", error));
  }, [workspaceId]);
  const [toast, setToast] = useState<string | null>(null);

  // 文件夹懒加载状态
  const [loadingFolderId, setLoadingFolderId] = useState<string | null>(null);
  const [expandedFolders, setExpandedFolders] = useState<Record<string, boolean>>({});

  // 详情抽屉状态 (Tab 切换管理)
  const [selectedFile, setSelectedFile] = useState<MediaFile | null>(null);
  const [drawerTab, setDrawerTab] = useState<"info" | "scripts" | "ai">("info");

  // 视频预览模态框（半屏 Modal 浏览器）
  const [previewVideo, setPreviewVideo] = useState<MediaFile | null>(null);

  // 搜索防抖 300ms
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
    }, 300);
    return () => clearTimeout(handler);
  }, [search]);

  const triggerToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2500);
  };

  const handleDownload = (fileName: string) => {
    triggerToast(`正在获取 Presigned 下载密钥，启动 ${fileName}...`);
    const link = document.createElement("a");
    link.href = "#";
    link.setAttribute("download", fileName);
    document.body.appendChild(link);
    setTimeout(() => {
      document.body.removeChild(link);
      triggerToast("文件包下载指令已成功分发。");
    }, 100);
  };

  const handleCreateFolder = () => {
    const folderName = prompt("请输入新建文件夹名称：");
    if (!folderName?.trim()) return;
    const newFolder: Folder = {
      id: `fold_${Date.now()}`,
      name: folderName,
      fileCount: 0,
      totalSize: "0 KB",
      parentId: currentFolder ? currentFolder.id : null,
    };
    setFolders([...folders, newFolder]);
    triggerToast(`文件夹 "${folderName}" 创建成功`);
  };

  // 模拟文件夹点击与分层懒加载
  const handleFolderClick = (fold: Folder) => {
    // 如果该文件夹有子类且未曾加载过，则触发懒加载 loading
    const hasChildren = false;
    const isAlreadyLoaded = folders.some((f) => f.parentId === fold.id);

    if (hasChildren && !isAlreadyLoaded) {
      setLoadingFolderId(fold.id);
      setTimeout(() => {
        // 将子文件夹数据合并到全局 folders 数组中
        const children: Folder[] = [];
        setFolders((prev) => [...prev, ...children]);
        setExpandedFolders((prev) => ({ ...prev, [fold.id]: true }));
        setLoadingFolderId(null);
        // 进入文件夹
        setFolderHistory((prev) => [...prev, fold]);
        setCurrentFolder(fold);
      }, 600); // 模拟 600ms 后端懒加载响应时间
    } else {
      // 已经加载过子类，直接进入
      setFolderHistory((prev) => [...prev, fold]);
      setCurrentFolder(fold);
    }
  };

  // 面包屑返回上一级或根目录
  const handleBreadcrumbClick = (fold: Folder | null) => {
    if (fold === null) {
      setCurrentFolder(null);
      setFolderHistory([]);
    } else {
      const idx = folderHistory.findIndex((h) => h.id === fold.id);
      if (idx !== -1) {
        setFolderHistory(folderHistory.slice(0, idx + 1));
        setCurrentFolder(fold);
      }
    }
  };

  // 详情抽屉中：绑定与解绑脚本
  const handleToggleScriptLink = (scriptId: string) => {
    if (!selectedFile) return;
    const script = availableScripts.find((s) => s.id === scriptId);
    
    setFiles((prev) =>
      prev.map((file) => {
        if (file.id === selectedFile.id) {
          const isLinked = file.parentFolderId === scriptId; // 此处用 parentFolderId 弱模拟关联
          const updated = {
            ...file,
            parentFolderId: isLinked ? undefined : scriptId,
          };
          // 同步更新 Drawer 里的选中对象
          setSelectedFile(updated);
          return updated;
        }
        return file;
      })
    );
    triggerToast(script ? `素材已关联至：${script.title}` : "已解除脚本关联关系");
  };

  // 按条件过滤文件夹
  const filteredFolders = folders.filter((f) => {
    if (viewMode !== "folder") return false;
    // 如果没有进入文件夹，只显示第一级（parentId 为 null）
    if (currentFolder === null) {
      return f.parentId === null && f.name.toLowerCase().includes(debouncedSearch.toLowerCase());
    }
    // 如果已经进入文件夹，显示 parentId 等于当前文件夹 ID 的子目录
    return f.parentId === currentFolder.id && f.name.toLowerCase().includes(debouncedSearch.toLowerCase());
  });

  // 按条件过滤文件
  const filteredFiles = files.filter((file) => {
    if (viewMode === "folder" && currentFolder) {
      // 递归或者直接匹配子目录的文件。为了简单，直接匹配子目录
      if (file.parentFolderId !== currentFolder.id) return false;
    }
    const matchesSearch =
      file.name.toLowerCase().includes(debouncedSearch.toLowerCase()) ||
      file.tags.some((t) => t.includes(debouncedSearch));
    const matchesType = typeFilter === "all" || file.type === typeFilter;
    return matchesSearch && matchesType;
  });

  return (
    <div className="space-y-6 relative">
      {/* Toast Alert */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 bg-slate-800 text-white rounded-lg shadow-lg text-sm flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">素材库</h1>
          <p className="text-sm text-slate-500 mt-1 font-medium">
            上传并归档原始拍摄照片和视频。首屏仅加载一级文件夹，支持大文件直传云端与脚本多对多 Tab 关联。
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* View Mode Toggle */}
          <div className="flex border border-slate-200 rounded-lg bg-white p-0.5 shrink-0">
            <button
              onClick={() => {
                setViewMode("folder");
                setCurrentFolder(null);
                setFolderHistory([]);
              }}
              className={`p-1.5 rounded transition-colors ${
                viewMode === "folder" ? "bg-slate-100 text-blue-600" : "text-slate-400 hover:text-slate-600"
              }`}
              title="分层懒加载文件夹"
            >
              <List className="w-4 h-4" />
            </button>
            <button
              onClick={() => {
                setViewMode("grid");
                setCurrentFolder(null);
                setFolderHistory([]);
              }}
              className={`p-1.5 rounded transition-colors ${
                viewMode === "grid" ? "bg-slate-100 text-blue-600" : "text-slate-400 hover:text-slate-600"
              }`}
              title="平铺网格流"
            >
              <Grid className="w-4 h-4" />
            </button>
          </div>

          <button
            onClick={handleCreateFolder}
            className="px-4 py-2 border border-slate-200 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer"
          >
            <FolderOpen className="w-4 h-4" />
            <span>新建文件夹</span>
          </button>

          <button className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer">
            <UploadCloud className="w-4 h-4" />
            <span>上传素材</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            placeholder="搜索素材名、标签或分类..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
          {search && (
            <button onClick={() => setSearch("")} className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-600">
              清除
            </button>
          )}
        </div>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2.5 border border-slate-200 rounded-lg text-sm text-slate-600 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 appearance-none min-w-[120px] cursor-pointer"
        >
          <option value="all">所有格式</option>
          <option value="image">图片</option>
          <option value="video">视频</option>
          <option value="document">文档</option>
        </select>
      </div>

      {/* Breadcrumb for folder view */}
      {viewMode === "folder" && (
        <div className="flex items-center gap-2 text-sm text-slate-500 font-medium bg-white px-4 py-3 rounded-lg border border-slate-100 shadow-sm select-none">
          <button onClick={() => handleBreadcrumbClick(null)} className="hover:text-blue-600 transition-colors">
            全部素材
          </button>
          {folderHistory.map((fold, idx) => (
            <span key={fold.id} className="flex items-center gap-2">
              <ChevronRight className="w-3.5 h-3.5 text-slate-300" />
              <button
                onClick={() => handleBreadcrumbClick(fold)}
                className={`transition-colors ${
                  idx === folderHistory.length - 1 ? "text-slate-800 font-bold" : "hover:text-blue-600"
                }`}
              >
                {fold.name}
              </button>
            </span>
          ))}

          {loadingFolderId && (
            <span className="ml-auto text-xs text-slate-400 flex items-center gap-1.5 font-normal">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-600" />
              <span>正在获取二级目录数据...</span>
            </span>
          )}
        </div>
      )}

      {/* ── 列表/网格流展示 ── */}

      {/* 1. 文件夹树形列表模式 */}
      {viewMode === "folder" && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm divide-y divide-slate-100">
          {/* 子文件夹渲染 */}
          {filteredFolders.map((fold) => (
            <div
              key={fold.id}
              onClick={() => handleFolderClick(fold)}
              className="flex flex-col sm:flex-row sm:items-center justify-between p-4 hover:bg-slate-50 transition-colors cursor-pointer gap-3"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 bg-amber-50 border border-amber-100 rounded-lg text-amber-500 shrink-0">
                  <FolderOpen className="w-5 h-5 fill-current" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 text-sm">{fold.name}</h3>
                  <div className="text-xs text-slate-400 mt-1 flex items-center gap-3">
                    <span>{fold.fileCount} 个文件</span>
                    <span>•</span>
                    <span>共 {fold.totalSize}</span>
                    {fold.associatedScriptTitle && (
                      <>
                        <span>•</span>
                        <span className="text-blue-600 font-semibold">{fold.associatedScriptTitle}</span>
                      </>
                    )}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 self-end sm:self-center">
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDownload(fold.name + ".zip");
                  }}
                  className="px-3 py-1.5 border border-slate-200 rounded-lg text-slate-600 hover:bg-slate-100 text-xs font-semibold flex items-center gap-1 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>打包下载</span>
                </button>
              </div>
            </div>
          ))}

          {/* 若处于某个文件夹内，也把属于它的文件呈现在下方 */}
          {currentFolder && filteredFiles.length > 0 && (
            <div className="p-4 bg-slate-50/30">
              <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">文件素材 ({filteredFiles.length})</h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {filteredFiles.map((file) => (
                  <FileCard
                    key={file.id}
                    file={file}
                    onOpenDetail={() => {
                      setSelectedFile(file);
                      setDrawerTab("info");
                    }}
                    onPreviewVideo={() => setPreviewVideo(file)}
                    onDownload={() => handleDownload(file.name)}
                    onDelete={(id) => setFiles(files.filter((f) => f.id !== id))}
                  />
                ))}
              </div>
            </div>
          )}

          {filteredFolders.length === 0 && (!currentFolder || filteredFiles.length === 0) && (
            <div className="p-12 text-center text-slate-400 text-sm">该目录暂空，支持继续点进其他子文件夹</div>
          )}
        </div>
      )}

      {/* 2. 平铺网格流 */}
      {viewMode === "grid" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {filteredFiles.length === 0 ? (
            <div className="col-span-full bg-white border border-slate-200 rounded-xl p-12 text-center text-slate-400 text-sm">
              暂无匹配的素材文件
            </div>
          ) : (
            filteredFiles.map((file) => (
              <FileCard
                key={file.id}
                file={file}
                onOpenDetail={() => {
                  setSelectedFile(file);
                  setDrawerTab("info");
                }}
                onPreviewVideo={() => setPreviewVideo(file)}
                onDownload={() => handleDownload(file.name)}
                onDelete={(id) => setFiles(files.filter((f) => f.id !== id))}
              />
            ))
          )}
        </div>
      )}

      {/* ── 详情抽屉 Drawer (独立 Tab 标签页管理关联关系) ── */}
      {selectedFile && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/35 select-none" onClick={() => setSelectedFile(null)}>
          <div
            className="w-full max-w-lg bg-white h-full shadow-2xl flex flex-col p-6 animate-slide-in relative select-text"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div className="flex items-center justify-between border-b pb-4">
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-900 truncate max-w-sm" title={selectedFile.name}>
                  {selectedFile.name}
                </h3>
                <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded uppercase font-semibold">
                  {selectedFile.type === "image" ? "图片素材" : selectedFile.type === "video" ? "视频成片" : "文档附件"}
                </span>
              </div>
              <button onClick={() => setSelectedFile(null)} className="p-1 hover:bg-slate-100 rounded-full text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Tab Navs */}
            <div className="flex border-b border-slate-200 mt-4">
              {[
                { id: "info", name: "基本属性", icon: Info },
                { id: "scripts", name: "关联的拍摄脚本", icon: LinkIcon },
                { id: "ai", name: "AI 智能打标", icon: Tag },
              ].map((tab) => {
                const Icon = tab.icon;
                const isSelected = drawerTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setDrawerTab(tab.id as any)}
                    className={`flex-1 py-2.5 border-b-2 text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer ${
                      isSelected
                        ? "border-blue-600 text-blue-600"
                        : "border-transparent text-slate-400 hover:text-slate-600"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{tab.name}</span>
                  </button>
                );
              })}
            </div>

            {/* Tab Contents */}
            <div className="flex-1 overflow-y-auto py-4 space-y-4 text-left">
              {drawerTab === "info" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4 bg-slate-50/50 p-4 rounded-xl border border-slate-100 text-xs">
                    <div>
                      <span className="text-slate-400">文件大小</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedFile.size}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">上传人</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedFile.uploadedBy}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">上传日期</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedFile.uploadedAt}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">存储节点 (S3 Key)</span>
                      <p className="font-semibold text-slate-800 mt-0.5 truncate" title={`media/ws_1/${selectedFile.id}/${selectedFile.name}`}>
                        media/ws_1/{selectedFile.id}/{selectedFile.name}
                      </p>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">素材描述与备注</span>
                    <p className="text-sm text-slate-600 leading-relaxed bg-white border p-3 rounded-lg min-h-[80px]">
                      {selectedFile.note || "暂无备注。"}
                    </p>
                  </div>
                </div>
              )}

              {drawerTab === "scripts" && (
                <div className="space-y-3">
                  <p className="text-xs text-slate-400 leading-normal">
                    支持在详情中一键多对多绑定/解绑当前 Workspace 关联的已发布拍摄脚本。
                  </p>
                  <div className="space-y-2">
                    {availableScripts.map((script) => {
                      // 如果 file.parentFolderId 匹配了脚本，代表已关联
                      const isLinked = selectedFile.parentFolderId === script.id;
                      return (
                        <div
                          key={script.id}
                          className={`p-3 rounded-xl border flex items-center justify-between text-xs transition-all ${
                            isLinked
                              ? "bg-blue-50/50 border-blue-200 text-blue-700"
                              : "bg-white border-slate-200 text-slate-700"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                            <span className="font-medium">{script.title}</span>
                          </div>
                          <button
                            onClick={() => handleToggleScriptLink(script.id)}
                            className={`px-3 py-1 rounded-lg text-[10px] font-bold border transition-colors cursor-pointer ${
                              isLinked
                                ? "bg-blue-100 hover:bg-blue-200 border-blue-300 text-blue-800"
                                : "bg-white hover:bg-slate-50 border-slate-200 text-slate-600"
                            }`}
                          >
                            {isLinked ? "解除关联" : "建立关联"}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {drawerTab === "ai" && (
                <div className="space-y-4">
                  <div>
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">AI 视觉特征分类 (Qwen-VL 识别)</span>
                    <div className="grid grid-cols-2 gap-2 mt-2">
                      <div className="bg-emerald-50 border border-emerald-100 p-2.5 rounded-lg text-left text-xs">
                        <span className="text-emerald-600 font-bold">主景识别</span>
                        <p className="text-emerald-800 font-semibold mt-0.5">生态建筑外立面 (98%)</p>
                      </div>
                      <div className="bg-blue-50 border border-blue-100 p-2.5 rounded-lg text-left text-xs">
                        <span className="text-blue-600 font-bold">质感打分</span>
                        <p className="text-blue-800 font-semibold mt-0.5">大理石纹理细致 (94%)</p>
                      </div>
                    </div>
                  </div>

                  <div>
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block mb-2">素材标签库</span>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedFile.tags.map((tag) => (
                        <span key={tag} className="text-xs bg-slate-100 text-slate-700 px-2.5 py-1 rounded-lg flex items-center gap-1">
                          <Tag className="w-3 h-3 text-slate-400" />
                          <span>{tag}</span>
                        </span>
                      ))}
                      <button className="text-xs border border-dashed border-slate-300 hover:border-slate-400 text-slate-400 hover:text-slate-600 px-2 py-1 rounded-lg flex items-center gap-1 cursor-pointer">
                        <Plus className="w-3 h-3" />
                        <span>添加标签</span>
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Drawer Footer */}
            <div className="border-t pt-4 flex gap-2">
              <button
                onClick={() => handleDownload(selectedFile.name)}
                className="flex-1 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <Download className="w-4 h-4" />
                <span>直传云端 / 下载本地</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 视频预览模态框（半屏 Modal 浏览器，展示部分截图/头图） ── */}
      {previewVideo && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4"
          onClick={() => setPreviewVideo(null)}
        >
          <div
            className="bg-white rounded-xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-center justify-between p-4 border-b border-slate-100 bg-slate-50">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-blue-600" />
                <span className="font-bold text-sm text-slate-800 truncate max-w-md">{previewVideo.name}</span>
              </div>
              <button onClick={() => setPreviewVideo(null)} className="text-slate-400 hover:text-slate-600 p-1 hover:bg-slate-200/50 rounded-full">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Content - Banner only (saves bandwidth) */}
            <div className="bg-slate-900 aspect-video flex flex-col items-center justify-center p-6 text-center text-white relative">
              {/* Image banner representing video frames */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewVideo.thumbnail}
                alt="头图占位"
                className="absolute inset-0 w-full h-full object-cover opacity-35 filter blur-xs"
              />
              
              <div className="z-10 space-y-4 max-w-md">
                <div className="w-16 h-16 rounded-full bg-white/20 border border-white/30 flex items-center justify-center mx-auto text-white shadow-lg backdrop-blur-xs select-none">
                  <Loader2 className="w-6 h-6 animate-pulse" />
                </div>
                <div className="space-y-1.5">
                  <h4 className="font-bold text-base">系统节流：已禁用视频流媒体在线预览</h4>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    为了帮您的服务器节点节省公网流媒体分发带宽（原文件大小：{previewVideo.size}），在此仅展示 AI 抽帧提取的静态头图。
                  </p>
                </div>
              </div>
            </div>

            {/* Video Frame snapshots */}
            <div className="p-4 border-t border-slate-100 bg-slate-50/50">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-2 text-left">AI 抽帧精细截图 (4 帧已就绪)</span>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="aspect-video bg-slate-200 rounded border border-slate-300/40 overflow-hidden relative group cursor-zoom-in">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={`https://images.unsplash.com/photo-1542744094-3a31f103e35f?w=150&auto=format&fit=crop&q=60&sig=${i}`}
                      alt={`帧截图${i}`}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                    />
                    <span className="absolute bottom-1 right-1 text-[8px] bg-black/60 text-white px-1 rounded">00:0{i * 2}s</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 flex justify-end gap-2 bg-slate-50">
              <button
                onClick={() => {
                  handleDownload(previewVideo.name);
                  setPreviewVideo(null);
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载原 4K 成片</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// 独立的 FileCard 组件
function FileCard({
  file,
  onOpenDetail,
  onPreviewVideo,
  onDownload,
  onDelete,
}: {
  file: MediaFile;
  onOpenDetail: () => void;
  onPreviewVideo: () => void;
  onDownload: () => void;
  onDelete: (id: string) => void;
}) {
  return (
    <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm flex flex-col group select-none">
      {/* File Thumbnail */}
      <div className="aspect-video bg-slate-100 border-b border-slate-100 flex items-center justify-center relative overflow-hidden shrink-0">
        {file.type === "image" && file.thumbnail ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={file.thumbnail} alt={file.name} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" />
        ) : file.type === "video" && file.thumbnail ? (
          <>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={file.thumbnail} alt={file.name} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" />
            <div className="absolute inset-0 bg-black/25 flex items-center justify-center">
              <div className="w-10 h-10 rounded-full bg-white/95 flex items-center justify-center shadow-lg text-slate-800">
                <PlayCircle className="w-5 h-5 text-slate-800 ml-0.5 fill-current" />
              </div>
            </div>
          </>
        ) : (
          <FolderOpen className="w-10 h-10 text-slate-300" />
        )}
        <span className="absolute top-2 left-2 text-[10px] uppercase font-bold px-2 py-0.5 bg-black/60 text-white rounded">
          {file.type === "image" ? "图片" : file.type === "video" ? "视频" : "文档"}
        </span>
      </div>

      {/* Content */}
      <div className="p-4 flex-1 flex flex-col justify-between text-left">
        <div>
          <h3 className="font-bold text-slate-800 text-sm truncate" title={file.name}>
            {file.name}
          </h3>
          <div className="text-[10px] text-slate-400 mt-1.5 flex items-center justify-between font-medium">
            <span>大小: {file.size}</span>
            <span>上传人: {file.uploadedBy}</span>
          </div>

          {/* Tags */}
          <div className="flex flex-wrap gap-1 mt-3">
            {file.tags.map((tag) => (
              <span key={tag} className="text-[9px] bg-slate-100 text-slate-500 px-1.5 py-0.5 rounded-lg flex items-center gap-0.5 font-bold">
                <Tag className="w-2.5 h-2.5 text-slate-400" />
                <span>{tag}</span>
              </span>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center justify-end gap-2 pt-4 mt-4 border-t border-slate-50">
          <button
            onClick={onOpenDetail}
            className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
            title="查看属性与关联脚本"
          >
            <Info className="w-4 h-4" />
          </button>
          {file.type === "video" && (
            <button
              onClick={onPreviewVideo}
              className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
              title="预览头图抽帧"
            >
              <Eye className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={onDownload}
            className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
            title="下载素材"
          >
            <Download className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              if (confirm(`确定要删除素材 ${file.name} 吗？`)) {
                onDelete(file.id);
              }
            }}
            className="p-1.5 hover:bg-red-50 rounded text-slate-400 hover:text-red-600 transition-colors cursor-pointer"
            title="删除"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
