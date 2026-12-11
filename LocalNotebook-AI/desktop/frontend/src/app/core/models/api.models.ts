
export interface Notebook {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  documents_count: number;
}

export interface NotebookCreate {
  name: string;
  description?: string | null;
}

export interface NotebookUpdate {
  name?: string;
  description?: string | null;
}

export interface NotebookDocument {
  id: string;
  notebook_id: string;
  file_name: string;
  file_size: number;
  pages_count: number;
  status: string;
  created_at: string;
}

export interface ChatSource {
  source_id: number;
  document_id: string;
  file_name: string;
  pages: number[];
  page_reference: string;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
  retrieved_count: number;
  included_count: number;
  context_characters: number;
  truncated: boolean;
}

export interface AnswerPart {
  text?: string;
  source?: ChatSource;
}

export interface ChatHistoryMessage {
  id: string;
  notebook_id: string;
  role: 'user' | 'assistant';
  content: string;
  sources_json: string | null;
  created_at: string;
}

export interface ToolResponse {
  tool: string;
  answer: string;
  sources: ChatSource[];
}
