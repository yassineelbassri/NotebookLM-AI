
import {
  Component,
  Input,
  Output,
  EventEmitter,
  OnChanges,
  SimpleChanges,
  PLATFORM_ID,
  inject,
  afterNextRender
} from '@angular/core';

import { isPlatformBrowser } from '@angular/common';
import { NgxExtendedPdfViewerModule } from 'ngx-extended-pdf-viewer';

@Component({
  selector: 'app-pdf-viewer',
  standalone: true,
  imports: [NgxExtendedPdfViewerModule],
  templateUrl: './pdf-viewer.html',
  styleUrl: './pdf-viewer.scss'
})
export class PdfViewerComponent implements OnChanges {

  private platformId = inject(PLATFORM_ID);

  isBrowser = isPlatformBrowser(this.platformId);
  viewerReady = false;

  @Input() pdfUrl: string | null = null;
  @Input() page = 1;
  @Input() totalPages = 0;

  @Output() pageChanged = new EventEmitter<number>();

  currentPage = 1;

  constructor() {
    if (this.isBrowser) {
      afterNextRender(() => {
        this.viewerReady = true;
      });
    }
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['page']) {
      this.currentPage = Math.max(1, this.page || 1);
    }
  }

  onPageChange(page: number | undefined): void {
    if (page === undefined || !Number.isFinite(page)) return;

    this.currentPage = page;
    this.pageChanged.emit(page);
  }
}
