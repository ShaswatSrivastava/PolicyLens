import axios from "axios";
import type {
  AuthTokenResponse,
  BulkImportResponse,
  CatalogStats,
  ChatConversationSummary,
  ChatResponse,
  Checklist,
  ChecklistItem,
  EligibilityCheckResponse,
  Language,
  LiveGovResult,
  SchemeDetail,
  SchemeSummary,
  User,
} from "@/types";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("policylens_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authApi = {
  register: async (payload: {
    name: string;
    email: string;
    password: string;
    preferred_language: Language;
  }): Promise<AuthTokenResponse> => {
    const { data } = await api.post<AuthTokenResponse>("/auth/register", payload);
    return data;
  },
  login: async (payload: {
    email: string;
    password: string;
  }): Promise<AuthTokenResponse> => {
    const { data } = await api.post<AuthTokenResponse>("/auth/login", payload);
    return data;
  },
  me: async (): Promise<User> => {
    const { data } = await api.get<User>("/auth/me");
    return data;
  },
  dashboard: async () => {
    const { data } = await api.get("/auth/dashboard");
    return data;
  },
};

export const schemesApi = {
  list: async (params?: Record<string, string | boolean | undefined>) => {
    const { data } = await api.get<{
      total: number;
      schemes: SchemeSummary[];
      live_gov_results?: LiveGovResult[];
      live_search_mode?: string | null;
    }>("/schemes", { params });
    return data;
  },
  search: async (q: string, state?: string, category?: string) => {
    const { data } = await api.get<{
      total: number;
      schemes: SchemeSummary[];
      live_gov_results?: LiveGovResult[];
      live_search_mode?: string | null;
    }>("/schemes/search", { params: { q, state, category } });
    return data;
  },
  catalogStats: async (): Promise<CatalogStats> => {
    const { data } = await api.get<CatalogStats>("/schemes/catalog/stats");
    return data;
  },
  detail: async (id: string, lang: Language = "en"): Promise<SchemeDetail> => {
    const { data } = await api.get<SchemeDetail>(`/schemes/${id}`, {
      params: { lang },
    });
    return data;
  },
  ingest: async (payload: {
    source_url?: string;
    raw_text?: string;
    scheme_id?: string;
    category?: string;
    government_level?: string;
    state_name?: string;
    language?: string;
  }) => {
    const { data } = await api.post("/schemes/ingest", payload);
    return data;
  },
  saveOfficial: async (payload: {
    source_url: string;
    raw_text?: string;
    scheme_id?: string;
    category?: string;
    government_level?: string;
    state_name?: string;
    language?: string;
  }) => {
    const { data } = await api.post("/schemes/save-official", payload);
    return data;
  },
  bulkImport: async (formData: FormData): Promise<BulkImportResponse> => {
    const { data } = await api.post<BulkImportResponse>("/schemes/bulk-import", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  crawlerSync: async (payload: {
    urls?: string[];
    category_hint?: string;
    state_hint?: string;
    limit?: number;
  }): Promise<BulkImportResponse> => {
    const { data } = await api.post<BulkImportResponse>("/schemes/crawler/sync", payload);
    return data;
  },
  ingestPdf: async (formData: FormData) => {
    const { data } = await api.post("/schemes/ingest-pdf", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  schedulerStatus: async () => {
    const { data } = await api.get("/schemes/scheduler/status");
    return data;
  },
};

export const eligibilityApi = {
  check: async (payload: {
    profile: Record<string, unknown>;
    language: Language;
    scheme_ids?: string[];
    state_filter?: string;
    category_filter?: string;
    include_ai_explanation?: boolean;
    save_to_profile?: boolean;
  }): Promise<EligibilityCheckResponse> => {
    const { data } = await api.post<EligibilityCheckResponse>(
      "/eligibility/check",
      payload
    );
    return data;
  },
  history: async () => {
    const { data } = await api.get("/eligibility/history");
    return data;
  },
};

export const chatApi = {
  send: async (payload: {
    message: string;
    conversation_id?: string | null;
    language?: Language;
    profile_override?: Record<string, unknown>;
  }): Promise<ChatResponse> => {
    const { data } = await api.post<ChatResponse>("/chat", payload);
    return data;
  },
  historyList: async () => {
    const { data } = await api.get<{ conversations: ChatConversationSummary[] }>(
      "/chat/history"
    );
    return data.conversations;
  },
  conversationMessages: async (conversation_id: string) => {
    const { data } = await api.get("/chat/history", {
      params: { conversation_id },
    });
    return data.messages;
  },
};

export const checklistsApi = {
  list: async (): Promise<Checklist[]> => {
    const { data } = await api.get<Checklist[]>("/checklists");
    return data;
  },
  create: async (scheme_id: string, notes?: string): Promise<Checklist> => {
    const { data } = await api.post<Checklist>("/checklists", {
      scheme_id,
      notes,
    });
    return data;
  },
  update: async (
    id: number,
    payload: { items?: ChecklistItem[]; notes?: string }
  ): Promise<Checklist> => {
    const { data } = await api.patch<Checklist>(`/checklists/${id}`, payload);
    return data;
  },
  remove: async (id: number): Promise<void> => {
    await api.delete(`/checklists/${id}`);
  },
};
