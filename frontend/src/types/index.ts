export interface LLMModel {
  id: string;
  name: string;
  provider: string;
  description: string;
  max_tokens: number;
  input_cost_per_1k: number;
  output_cost_per_1k: number;
  supports_vision: boolean;
}

export interface FileItem {
  id: string;
  project_id: string;
  filename: string;
  file_type: 'pdf' | 'image' | 'video' | 'audio' | 'url' | 'text';
  file_size_bytes: number;
  storage_url?: string;
  source_url?: string;
  status: 'queued' | 'pending' | 'processing' | 'completed' | 'failed';
  is_favorite: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  description?: string;
  created_at: string;
}

export interface SummaryItem {
  summary_type: string;
  title: string;
  content: string;
  cached?: boolean;
  version?: number;
}

export interface KnowledgeBaseStatus {
  file_id: string;
  status: 'queued' | 'pending' | 'processing' | 'completed' | 'failed';
  file_status?: string;
  version: number;
  total_pages: number;
  pages_processed: number;
  last_completed_batch: number;
  total_batches: number;
  total_words: number;
  retry_count?: number;
  error_message?: string | null;
}

export interface LLMUsageMetrics {
  model_name: string;
  provider: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  response_time_ms: number;
  estimated_cost_usd: number;
}

export interface DocumentCoverage {
  total_pages: number;
  summarized_pages: number;
  remaining_pages: number;
  total_words: number;
  summarized_words: number;
  remaining_words: number;
  chunk_char_limit: number;
  chunks_processed: number;
  total_chunks: number;
  next_chunk_offset?: number | null;
  model_used: string;
}

export interface SummaryResponse {
  file_id: string;
  summaries: SummaryItem[];
  metrics: LLMUsageMetrics;
  coverage?: DocumentCoverage;
  kb_status?: KnowledgeBaseStatus;
}

export interface Citation {
  chunk_id: string;
  page_number?: number;
  timestamp_seconds?: number;
  source_text: string;
}

export interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  model_name?: string;
  created_at: string;
}
