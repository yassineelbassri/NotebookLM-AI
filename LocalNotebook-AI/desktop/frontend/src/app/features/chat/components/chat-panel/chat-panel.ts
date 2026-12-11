
import {
  Component,
  Input,
  Output,
  EventEmitter,
  inject,
  NgZone,
  ChangeDetectorRef,
  OnChanges,
  SimpleChanges
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CommonModule } from '@angular/common';
import { NotebookApiService } from '../../../../core/services/notebook-api.service';
import {
  ChatSource,
  AnswerPart,
  ChatHistoryMessage
} from '../../../../core/models/api.models';

@Component({
  selector: 'app-chat-panel',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './chat-panel.html',
  styleUrl: './chat-panel.scss'
})
export class ChatPanelComponent implements OnChanges {
  @Input() notebookId = 'default';

  @Output() sourceSelected = new EventEmitter<ChatSource>();

  private api = inject(NotebookApiService);
  private zone = inject(NgZone);
  private cdr = inject(ChangeDetectorRef);

  question = '';
  answer = '';
  sources: ChatSource[] = [];
  parts: AnswerPart[] = [];
  loading = false;
  error = '';
  history: ChatHistoryMessage[] = [];

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['notebookId'] && this.notebookId) {
      this.loadHistory();
    }
  }

  loadHistory(): void {
    this.api.getChatHistory(this.notebookId).subscribe({
      next: history => {
        this.history = history;
        this.cdr.detectChanges();
      },
      error: () => {
        this.history = [];
      }
    });
  }

  clearHistory(): void {
    this.api.clearChatHistory(this.notebookId).subscribe({
      next: () => {
        this.history = [];
        this.answer = '';
        this.parts = [];
        this.sources = [];
        this.cdr.detectChanges();
      }
    });
  }

  generateTool(
    tool: 'summary' | 'questions' | 'quiz' | 'flashcards'
  ): void {
    this.loading = true;
    this.error = '';
    this.answer = '';
    this.parts = [];
    this.sources = [];

    this.api.generateTool(this.notebookId, tool).subscribe({
      next: response => {
        this.answer = response.answer;
        this.sources = response.sources || [];
        this.parts = this.parseReferences(this.answer, this.sources);
        this.loading = false;
        this.loadHistory();
      },
      error: err => {
        this.error = err.error?.detail || 'Impossible de générer cet outil.';
        this.loading = false;
      }
    });
  }

  sendQuestion(): void {
    const question = this.question.trim();

    if (!question || this.loading) return;

    this.loading = true;
    this.error = '';
    this.answer = '';
    this.parts = [];
    this.sources = [];

    this.history = [
      ...this.history,
      {
        id: `user-${Date.now()}`,
        notebook_id: this.notebookId,
        role: 'user',
        content: question,
        sources_json: null,
        created_at: new Date().toISOString()
      }
    ];

    void this.api.streamQuestion(
      question,
      this.notebookId,
      delta => {
        this.zone.run(() => {
          this.answer += delta;
          this.parts = this.parseReferences(this.answer, this.sources);
          this.cdr.detectChanges();
        });
      },
      sources => {
        this.zone.run(() => {
          this.sources = sources;
          this.parts = this.parseReferences(this.answer, this.sources);
          this.cdr.detectChanges();
        });
      }
    ).then(response => {
      this.zone.run(() => {
        this.answer = response.answer;
        this.sources = response.sources || [];
        this.parts = this.parseReferences(this.answer, this.sources);
        this.loading = false;
        this.question = '';
        this.loadHistory();
        this.cdr.detectChanges();
      });
    }).catch(err => {
      this.zone.run(() => {
        this.error = err instanceof Error
          ? err.message
          : 'Impossible de contacter le serveur.';
        this.loading = false;
        this.cdr.detectChanges();
      });
    });
  }

  private parseReferences(
    answer: string,
    sources: ChatSource[]
  ): AnswerPart[] {
    const parts: AnswerPart[] = [];
    const regex = /\[Source\s+(\d+)\]/g;

    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = regex.exec(answer)) !== null) {
      if (match.index > lastIndex) {
        parts.push({ text: answer.slice(lastIndex, match.index) });
      }

      const sourceId = Number(match[1]);
      const source = sources.find(s => s.source_id === sourceId);

      if (source) {
        parts.push({ source });
      } else {
        parts.push({ text: match[0] });
      }

      lastIndex = regex.lastIndex;
    }

    if (lastIndex < answer.length) {
      parts.push({ text: answer.slice(lastIndex) });
    }

    return parts;
  }

  openSource(source: ChatSource): void {
    this.sourceSelected.emit(source);
  }
}
