import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const api = {
  // Health check
  healthCheck: async () => {
    const response = await apiClient.get('/healthz');
    return response.data;
  },

  // Query endpoint
  query: async (payload) => {
    const response = await apiClient.post('/query', payload);
    return response.data;
  },

  // Ingestion endpoints
  triggerFullIngest: async () => {
    const response = await apiClient.post('/ingest/run');
    return response.data;
  },

  // Document endpoints
  listDocuments: async () => {
    const response = await apiClient.get('/documents');
    return response.data;
  },

  getDocumentContent: async (path) => {
    const response = await apiClient.get('/documents/content', {
      params: { path },
    });
    return response.data;
  },

  getDocumentStats: async () => {
    const response = await apiClient.get('/documents/stats');
    return response.data;
  },

  // ChromaDB endpoints
  getChromaStats: async () => {
    const response = await apiClient.get('/chroma/stats');
    return response.data;
  },

  // Metadata endpoints
  generateMetadata: async (incremental = false) => {
    const response = await apiClient.post('/metadata/generate', null, {
      params: { incremental },
    });
    return response.data;
  },

  getMetadataSummary: async () => {
    const response = await apiClient.get('/metadata/summary');
    return response.data;
  },
};

export default api;
