import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./features/notebooks/pages/notebook-page/notebook-page')
        .then(module => module.NotebookPageComponent)
  },
  {
    path: 'notebooks/:notebookId',
    loadComponent: () =>
      import('./features/notebooks/pages/notebook-page/notebook-page')
        .then(module => module.NotebookPageComponent)
  },
];