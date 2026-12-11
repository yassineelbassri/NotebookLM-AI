
import { Component, OnInit, inject, ChangeDetectorRef, ViewChild } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { NotebookApiService } from '../../../../core/services/notebook-api.service';
import { ChatPanelComponent } from '../../../chat/components/chat-panel/chat-panel';
import { PdfViewerComponent } from '../../../documents/components/pdf-viewer/pdf-viewer';
import {
  NotebookDocument,
  ChatSource,
  Notebook
} from '../../../../core/models/api.models';


@Component({
  selector: 'app-notebook-page',
  standalone: true,
  imports: [FormsModule, ChatPanelComponent, PdfViewerComponent],
  templateUrl: './notebook-page.html',
  styleUrl: './notebook-page.scss'
})
export class NotebookPageComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private api = inject(NotebookApiService);
  private cdr = inject(ChangeDetectorRef);
  private router = inject(Router);
  @ViewChild(ChatPanelComponent) chatPanel?: ChatPanelComponent;

  notebookId = 'default';
  notebooks: Notebook[] = [];
  showNotebookModal = false;
  editingNotebookId: string | null = null;
  newNotebookName = '';
  newNotebookDescription = '';
  pendingDocuments: File[] = [];
  notebookMenuId: string | null = null;
  notebookName = '';
  documents: NotebookDocument[] = [];
  selectedDocument: NotebookDocument | null = null;
  selectedPage = 1;
  pdfUrl: string | null = null;
  loading = false;
  error = '';
  ngOnInit(): void {
    this.route.paramMap.subscribe(params => {
      const id = params.get('notebookId');
      this.loadNotebooks(id);
    });
  }

  loadNotebooks(preferredId: string | null = null): void {
    this.api.getNotebooks().subscribe({
      next: notebooks => {
        this.notebooks = notebooks;

        if (notebooks.length === 0) {
          this.notebookId = 'default';
          this.documents = [];
          this.selectedDocument = null;
          this.pdfUrl = null;
          this.cdr.detectChanges();
          return;
        }

        const notebook =
          notebooks.find(item => item.id === preferredId) ||
          notebooks[0];

        this.notebookId = notebook.id;
        this.notebookName = notebook.name;

        if (preferredId !== notebook.id) {
          void this.router.navigate(['/notebooks', notebook.id], {
            replaceUrl: true
          });
        }

        this.loadDocuments();
      },
      error: err => {
        this.error = err.error?.detail || 'Impossible de charger les notebooks.';
        this.cdr.detectChanges();
      }
    });
  }

  createNotebook(): void {
    const name = this.newNotebookName.trim();
    if (!name) return;

    if (this.editingNotebookId) {
      this.renameNotebook();
      return;
    }

    this.api.createNotebook({
      name,
      description: this.newNotebookDescription.trim() || null
    }).subscribe({
      next: notebook => {
        const uploads = this.pendingDocuments.map(file =>
          this.api.uploadDocument(notebook.id, file)
        );

        const openNotebook = () => {
          this.closeNotebookModal();
          this.notebooks = [notebook, ...this.notebooks];
          void this.router.navigate(['/notebooks', notebook.id]);
        };

        if (uploads.length) {
          forkJoin(uploads).subscribe({
            next: () => openNotebook(),
            error: err => {
              this.error = err.error?.detail || 'Le notebook a été créé, mais un PDF n’a pas pu être importé.';
              openNotebook();
            }
          });
        } else {
          openNotebook();
        }
      },
      error: err => {
        this.error = err.error?.detail || 'Impossible de créer le notebook.';
      }
    });
  }

  selectNotebook(notebook: Notebook): void {
    if (notebook.id === this.notebookId) return;
    void this.router.navigate(['/notebooks', notebook.id]);
  }

  openCreateModal(): void {
    this.editingNotebookId = null;
    this.newNotebookName = '';
    this.newNotebookDescription = '';
    this.pendingDocuments = [];
    this.showNotebookModal = true;
  }

  closeNotebookModal(): void {
    this.showNotebookModal = false;
    this.editingNotebookId = null;
    this.newNotebookName = '';
    this.newNotebookDescription = '';
    this.pendingDocuments = [];
  }

  onModalFilesSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.pendingDocuments = Array.from(input.files || []);
  }

  toggleNotebookMenu(notebookId: string): void {
    this.notebookMenuId =
      this.notebookMenuId === notebookId ? null : notebookId;
  }

  startRename(notebook?: Notebook): void {
    const target = notebook || this.notebooks.find(
      notebook => notebook.id === this.notebookId
    );
    if (!target) return;

    this.editingNotebookId = target.id;
    this.newNotebookName = target.name;
    this.newNotebookDescription = target.description || '';
    this.pendingDocuments = [];
    this.showNotebookModal = true;
    this.notebookMenuId = null;
  }

  renameNotebook(): void {
    if (!this.editingNotebookId) return;

    const name = this.newNotebookName.trim();
    if (!name) return;

    this.api.updateNotebook(this.editingNotebookId, {
      name,
      description: this.newNotebookDescription.trim() || null
    }).subscribe({
      next: notebook => {
        this.notebooks = this.notebooks.map(item =>
          item.id === notebook.id ? notebook : item
        );
        this.closeNotebookModal();
      },
      error: err => {
        this.error = err.error?.detail || 'Impossible de renommer le notebook.';
      }
    });
  }

  deleteNotebook(notebookId?: string): void {
    const targetId = notebookId || this.notebookId;
    const notebook = this.notebooks.find(
      item => item.id === targetId
    );
    if (!notebook) return;

    if (!window.confirm(`Supprimer "${notebook.name}" ?`)) return;

    this.api.deleteNotebook(targetId).subscribe({
      next: () => this.loadNotebooks(),
      error: err => {
        this.error = err.error?.detail || 'Impossible de supprimer le notebook.';
      }
    });
    this.notebookMenuId = null;
  }

  generateTool(
    tool: 'summary' | 'questions' | 'quiz' | 'flashcards'
  ): void {
    this.chatPanel?.generateTool(tool);
  }

  uploadDocument(event: Event): void {
    const input = event.target as HTMLInputElement;
    const files = Array.from(input.files || []);
    if (!files.length) return;

    this.loading = true;
    forkJoin(files.map(file =>
      this.api.uploadDocument(this.notebookId, file)
    )).subscribe({
      next: () => {
        input.value = '';
        this.loadDocuments();
      },
      error: err => {
        input.value = '';
        this.loading = false;
        this.error = err.error?.detail || 'Impossible d’importer le PDF.';
        this.cdr.detectChanges();
      }
    });
  }

  deleteDocument(document: NotebookDocument): void {
    if (!window.confirm(`Supprimer "${document.file_name}" ?`)) return;

    this.api.deleteDocument(this.notebookId, document.id).subscribe({
      next: () => {
        if (this.selectedDocument?.id === document.id) {
          this.selectedDocument = null;
          this.pdfUrl = null;
        }
        this.loadDocuments();
      },
      error: err => {
        this.error = err.error?.detail || 'Impossible de supprimer le document.';
      }
    });
  }

  
  
  loadDocuments(): void {
    if (!this.notebookId) return;

    this.loading = true;
    this.error = '';
    this.cdr.detectChanges();

    this.api.getDocuments(this.notebookId).subscribe({
      next: (response: any) => {
        this.documents = Array.isArray(response)
          ? response
          : response ? [response] : [];

        this.loading = false;

        this.closePdfViewer();

        console.log('Nombre de documents :', this.documents.length);
        console.log('Loading :', this.loading);

        this.cdr.detectChanges();
      },

      error: err => {
        this.loading = false;
        this.error = err.error?.detail || 'Erreur de chargement.';
        this.cdr.detectChanges();
        console.error(err);
      }
    });
  }



  selectDocument(document: NotebookDocument, page = 1): void {
    this.selectedDocument = document;
    this.pdfUrl = this.api.getPdfUrl(this.notebookId, document.id);
    this.selectedPage = Math.max(1, page);
    this.cdr.detectChanges();
  }

  closePdfViewer(): void {
    this.selectedDocument = null;
    this.pdfUrl = null;
    this.selectedPage = 1;
  }

  openSource(source: ChatSource): void {
    const document = this.documents.find(
      doc => doc.id === source.document_id
    );

    if (!document) {
      this.error = `Document introuvable : ${source.file_name}`;
      return;
    }

    const page = source.pages?.[0] || 1;
    this.selectDocument(document, page);
  }

  onPageChanged(page: number): void {
    this.selectedPage = page;
  }
}
