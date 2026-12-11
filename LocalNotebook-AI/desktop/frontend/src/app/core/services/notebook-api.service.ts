
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  NotebookDocument,
  ChatResponse,
  ChatSource,
  Notebook,
  NotebookCreate,
  NotebookUpdate,
  ChatHistoryMessage,
  ToolResponse
} from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class NotebookApiService {
  private http = inject(HttpClient);
  private readonly baseUrl = 'http://127.0.0.1:8000/api';

  getDocuments(notebookId: string): Observable<NotebookDocument[]> {
    return this.http.get<NotebookDocument[]>(
      `${this.baseUrl}/notebooks/${notebookId}/documents`
    );
  }

  getPdfUrl(notebookId: string, documentId: string): string {
    return `${this.baseUrl}/notebooks/${notebookId}/documents/${documentId}/file`;
  }

  getNotebooks(): Observable<Notebook[]> {
    return this.http.get<Notebook[]>(
      `${this.baseUrl}/notebooks`
    );
  }

  getNotebook(notebookId: string): Observable<Notebook> {
    return this.http.get<Notebook>(
      `${this.baseUrl}/notebooks/${notebookId}`
    );
  }

  createNotebook(data: NotebookCreate): Observable<Notebook> {
    return this.http.post<Notebook>(
      `${this.baseUrl}/notebooks`,
      data
    );
  }

  updateNotebook(
    notebookId: string,
    data: NotebookUpdate
  ): Observable<Notebook> {
    return this.http.patch<Notebook>(
      `${this.baseUrl}/notebooks/${notebookId}`,
      data
    );
  }

  deleteNotebook(notebookId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.baseUrl}/notebooks/${notebookId}`
    );
  }

  uploadDocument(
    notebookId: string,
    file: File
  ): Observable<NotebookDocument> {
    const formData = new FormData();
    formData.append('file', file);

    return this.http.post<NotebookDocument>(
      `${this.baseUrl}/notebooks/${notebookId}/documents`,
      formData
    );
  }

  deleteDocument(
    notebookId: string,
    documentId: string
  ): Observable<void> {
    return this.http.delete<void>(
      `${this.baseUrl}/notebooks/${notebookId}/documents/${documentId}`
    );
  }

  askQuestion(question: string, notebookId: string): Observable<ChatResponse> {
    return this.http.post<ChatResponse>(
      `${this.baseUrl}/chat`,
      {
        question,
        notebook_id: notebookId,
        k: 4,
        max_context_chars: 12000,
        temperature: 0.3,
        max_tokens: 800
      }
    );
  }

  async streamQuestion(
    question: string,
    notebookId: string,
    onDelta: (delta: string) => void,
    onSources: (sources: ChatSource[]) => void
  ): Promise<ChatResponse> {
    const response = await fetch(
      `${this.baseUrl}/chat/stream`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          question,
          notebook_id: notebookId,
          k: 4,
          max_context_chars: 12000,
          temperature: 0.3,
          max_tokens: 800
        })
      }
    );

    if (!response.ok) {
      let detail = 'Impossible de contacter le serveur.';
      try {
        const error = await response.json();
        detail = error.detail || detail;
      } catch {}
      throw new Error(detail);
    }

    if (!response.body) {
      throw new Error('Le serveur ne prend pas en charge le streaming.');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let currentEvent = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n');
      buffer = blocks.pop() || '';

      for (const block of blocks) {
        let data = '';

        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            data += line.slice(5).trim();
          }
        }

        if (!data) continue;

        const payload = JSON.parse(data);

        if (currentEvent === 'sources') {
          onSources(payload.sources || []);
        } else if (currentEvent === 'delta') {
          onDelta(payload.delta || '');
        } else if (currentEvent === 'done') {
          return payload as ChatResponse;
        } else if (currentEvent === 'error') {
          throw new Error(payload.detail);
        }
      }
    }

    throw new Error('La réponse a été interrompue.');
  }

  getChatHistory(
    notebookId: string
  ): Observable<ChatHistoryMessage[]> {
    return this.http.get<ChatHistoryMessage[]>(
      `${this.baseUrl}/notebooks/${notebookId}/chat/history`
    );
  }

  clearChatHistory(notebookId: string): Observable<{ status: string }> {
    return this.http.delete<{ status: string }>(
      `${this.baseUrl}/notebooks/${notebookId}/chat/history`
    );
  }

  generateTool(
    notebookId: string,
    tool: 'summary' | 'questions' | 'quiz' | 'flashcards'
  ): Observable<ToolResponse> {
    return this.http.post<ToolResponse>(
      `${this.baseUrl}/notebooks/${notebookId}/tools/${tool}`,
      {}
    );
  }
}
