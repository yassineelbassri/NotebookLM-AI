# LocalNotebook AI

LocalNotebook AI est une application NotebookLM locale permettant d'importer
des PDF, de les indexer, de poser des questions via RAG et d'afficher les
réponses du LLM local avec leurs citations.

Toutes les données sont conservées sur la machine. Le modèle et les
traitements d'embedding peuvent être exécutés sans API cloud.

## Etat de developpement

### Etape 1 - Stabilisation du viewer PDF

Statut : implementation terminee, validation Angular reussie.

Modifications appliquees :

- La route `notebooks/:notebookId` est chargee en `loadComponent`.
- Cette route utilise `RenderMode.Client` dans le rendu Angular SSR.
- Le composant PDF utilise `ngSkipHydration`.
- Les autres routes conservent le pre-rendu SSR existant.
- La liste explicite des hosts autorises contient `localhost` et `127.0.0.1`.

Fichiers concernes :

- `desktop/frontend/src/app/app.routes.ts`
- `desktop/frontend/src/app/app.routes.server.ts`
- `desktop/frontend/src/app/features/notebooks/pages/notebook-page/notebook-page.html`
- `desktop/frontend/angular.json`

Pourquoi cette correction :

- `ngx-extended-pdf-viewer` manipule des elements DOM et utilise
  `requestAnimationFrame`.
- Ces API du navigateur ne sont pas disponibles lors du prerendu ou de
  l'hydratation serveur.
- L'erreur `PdfShyButtonComponent.updateButtonImage` indiquait que le
  composant interne etait initialise avant l'existence d'un DOM navigateur.
- L'isolation de la route PDF dans le contexte navigateur evite
  cette execution serveur sans desactiver tout le SSR.

Validation effectuee :

- `npm run build` reussit.
- Angular produit les bundles navigateur et serveur.
- La route notebook retourne HTTP 200 sur le serveur SSR de Angular.
- L'ancienne erreur SSR du composant PDF ne doit plus apparaitre.

### Etape 2 - Streaming des reponses RAG

Statut : implementation terminee, validation sans contexte reussie.

Modifications appliquees :

- Ajout d'une route FastAPI `POST /api/chat/stream`.
- Ajout du mode `stream: true` dans la requete llama.cpp.
- Lecture des morceaux SSE envoyes par llama.cpp.
- Transformation des morceaux en evenements SSE pour Angular.
- Ajout de l'affichage progressif des tokens dans le panneau de chat.
- Conservation des sources, pages, compteurs RAG et informations de
  troncature dans l'evenement final `done`.
- Conservation de `POST /api/chat` pour les clients non-streaming.

Fichiers concernes :

- `desktop/backend/app/api/routes/chat.py`
- `desktop/backend/app/llm/client.py`
- `desktop/backend/app/rag/rag_service.py`
- `desktop/backend/app/schemas/chat.py`
- `desktop/frontend/src/app/core/services/notebook-api.service.ts`
- `desktop/frontend/src/app/features/chat/components/chat-panel/chat-panel.ts`

Evenements SSE produits :

1. `sources` : sources RAG disponibles avant la generation.
2. `delta` : texte genere progressivement.
3. `done` : reponse finale complete et metadonnees RAG.
4. `error` : erreur de communication avec llama.cpp.

Validation effectuee :

- Compilation Python reussie.
- Un appel SSE avec un notebook inexistant retourne HTTP 200.
- Les evenements `sources` puis `done` sont recus.
- La reponse indique correctement qu'aucun passage pertinent n'a ete trouve.

### Etape 3 - Validation navigateur du PDF et du streaming

Statut : validee.

Validation effectuee :

1. FastAPI, llama.cpp et Angular ont ete demarres ensemble.
2. La route notebook a charge les deux documents disponibles.
3. Le premier PDF s'affiche avec 23 pages dans le viewer.
4. Une reponse RAG a ete affichee progressivement.
5. Les sources finales ont ete affichees avec leurs numeros de page.
6. Une citation a ouvert `large_language_models_overview_ver1.pdf` a la page 47.
7. Aucun chargement bloque n'a ete conserve apres la fin du streaming.

Correction supplementaire ajoutee :

- Les callbacks de streaming sont executes via `NgZone.run()`.
- `ChangeDetectorRef.detectChanges()` applique explicitement les deltas,
  les sources et la fin du chargement.
- La coupure CRLF des evenements SSE est normalisee.

Fichiers concernes :

- `desktop/frontend/src/app/features/chat/components/chat-panel/chat-panel.ts`
- `desktop/frontend/src/app/core/services/notebook-api.service.ts`

### Etape 4 - Mesure des performances RAG

Statut : instrumentation ajoutee et premiere mesure recueillie.

Mesures disponibles dans l'evenement SSE `done` :

- `embedding_ms`
- `chroma_search_ms`
- `vector_store_init_ms`
- `pipeline_before_context_ms`
- `context_build_ms`
- `prompt_build_ms`
- `pre_llm_ms`
- `llm_first_token_ms`
- `llm_generation_ms`
- `total_request_ms`

Mesures observees :

Premiere requete apres demarrage du backend :

- Embedding : 65,46 ms.
- Recherche ChromaDB : 49,85 ms.
- Initialisation du vector store : 141,99 ms.
- Temps RAG avant construction du contexte : 11 531,49 ms.
- Temps avant le premier token LLM : 781,40 ms.
- Generation LLM : 2 379,87 ms.
- Requete totale : 13 912,12 ms.

La majorite du premier cout vient du chargement initial du modele
d'embeddings dans le processus backend. Le fichier n'est pas recharge
pour une seconde requete.

Deuxieme requete avec les caches chauds :

- Embedding : 14,03 ms.
- Recherche ChromaDB : 5,39 ms.
- Initialisation du vector store : 8,68 ms.
- Temps RAG avant LLM : 28,75 ms.
- Temps avant le premier token LLM : 937,96 ms.
- Generation LLM : 2 527,72 ms.
- Requete totale : 2 557,13 ms.

Mesure llama.cpp observee pendant les tests :

- Prompt eval : environ 9,0 ms a 3,1 ms/token selon la taille du contexte.
- Generation : environ 75 tokens/seconde.
- Le serveur reste actif entre les questions.
- Le modele n'est pas charge une seconde fois.
- Le lancement utilise `-ngl 99`, permettant l'offload GPU.

## Etape suivante recommandee

Les performances RAG sont maintenant mesurees. Le prochain travail consiste
a comparer plusieurs tailles de contexte et nombres de chunks a partir de ces
mesures, puis a conserver les meilleurs parametres sans degrader les citations.

De plus, verifier :

- Que llama.cpp reste actif entre deux questions.
- Que le modele n'est pas charge une seconde fois.
- Que `-ngl` active bien le GPU offloading sur la RTX 5060.
- Que les options llama.cpp sont adaptees a 8 Go de VRAM et 16 Go de RAM.
- Que le changement de contexte ne degrade pas la pertinence des citations.

Ne reduire ni le nombre de chunks ni la taille du contexte avant d'avoir
ces mesures.

### Etape 5 - Gestion complete des notebooks

Statut : implementation terminee et build Angular valide.

Validation : build Angular reussi, API notebook disponible, interface
naviguant vers les notebooks existants, import et suppression exposes.

Fonctionnalites integrees :

- Liste des notebooks depuis `GET /api/notebooks`.
- Creation d'un notebook depuis l'interface.
- Selection dynamique par URL `/notebooks/:notebookId`.
- Renommage via `PATCH /api/notebooks/{notebook_id}`.
- Suppression complete avec nettoyage SQLite, ChromaDB et fichiers PDF.
- Import de PDF depuis Angular.
- Suppression individuelle d'un document.
- Selection multiple de documents possible sur une meme liste.

Fichiers Angular principaux :

- `desktop/frontend/src/app/features/notebooks/pages/notebook-page/notebook-page.ts`
- `desktop/frontend/src/app/features/notebooks/pages/notebook-page/notebook-page.html`
- `desktop/frontend/src/app/core/services/notebook-api.service.ts`

### Etape 6 - Historique des conversations

Statut : conversations indépendantes disponibles dans l'application Android.

Le backend conserve les conversations dans `notebook_conversations` et relie
chaque message à son notebook et à sa conversation. Les anciens messages sont
regroupés automatiquement dans une conversation « Historique existant », sans
suppression de données. Les routes historiques par notebook restent disponibles
pour préserver la compatibilité avec l'interface desktop actuelle.

Validation : tests API pour la séparation des messages, le renommage, la
suppression, le streaming, les résultats d'outils et la migration d'un ancien
historique.

Routes de conversation :

- `GET /api/notebooks/{notebook_id}/conversations`
- `POST /api/notebooks/{notebook_id}/conversations`
- `PATCH /api/notebooks/{notebook_id}/conversations/{conversation_id}`
- `DELETE /api/notebooks/{notebook_id}/conversations/{conversation_id}`
- `GET /api/notebooks/{notebook_id}/conversations/{conversation_id}/messages`
- `DELETE /api/notebooks/{notebook_id}/conversations/{conversation_id}/messages`

### Etape 7 - Outils documentaires avancés

Statut : implementation API et interface ajoutees.

Validation : route inconnue retournant correctement HTTP 404 avec
`Outil inconnu.`. Les quatre outils necessitent llama.cpp actif pour
valider la generation complete.

Actions disponibles :

- Resume structuré.
- Questions suggérées.
- QCM de cinq questions.
- Fiches de révision.

Route :

```text
POST /api/notebooks/{notebook_id}/tools/{tool}
```

Valeurs de `tool` : `summary`, `questions`, `quiz`, `flashcards`.

### Etape 8 - Application Android

Statut : migration vers un fonctionnement local hors ligne implementee ;
l'inference sur appareil reste a valider. La structure Compose existante et
sa navigation sont conservees ; le dialogue des parametres sert maintenant a
importer les modeles locaux.

Le projet source se trouve dans `android/` :

- Interface Jetpack Compose Material 3 existante, sans refonte de l'ecran ni
  de la navigation.
- Notebooks, conversations, messages, PDF et passages indexes stockes
  localement dans SQLite et le stockage prive de l'application.
- Import et extraction locale de PDF, decoupage en passages et embeddings
  multilingues E5 calcules sur l'appareil ; recherche par similarite cosinus
  dans les passages du notebook.
- Reponses RAG et outils documentaires generes sur l'appareil par llama.cpp,
  avec les citations vers le nom du PDF et ses pages.
- Aucun acces reseau requis par l'application Android ; le backend Desktop
  et son interface ne sont pas modifies.

Modeles a importer dans le dialogue des parametres Android :

- Un modele Qwen au format `.gguf` (par exemple Qwen3-4B Q4_K_M).
- `e5-small.onnx` et `e5-small.model`, produits a partir du checkpoint E5
  local avec `android/scripts/export_e5_onnx.py`. Le checkpoint doit inclure
  `sentencepiece.bpe.model`. Exemple depuis la racine du depot :

  ```powershell
  python -m pip install torch transformers onnx
  python android/scripts/export_e5_onnx.py `
    --model-dir C:\chemin\vers\multilingual-e5-small `
    --output-dir C:\chemin\vers\e5-android
  ```

  Importer ensuite le fichier `.onnx` et le fichier tokenizer `.model` dans
  l'application. Les modeles, en particulier le GGUF de plusieurs Go, doivent
  etre disponibles localement sur l'appareil.

Compilation Android : JDK 17, Android SDK 36, NDK `29.0.13113456`, CMake
`3.31.6` et le compilateur Protocol Buffers (`protoc` 36.2) sur le PATH sont
requis. Depuis `android/` :

```powershell
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon
```

Le Kotlin Android, les 9 tests unitaires et la compilation native pour
`arm64-v8a` et `x86_64` reussissent ; l'APK debug est genere. L'inference sur
appareil reste a valider. Dans un dossier OneDrive, Gradle peut echouer si
OneDrive verrouille ou bloque le nettoyage de ses sorties.

### Etape 9 - Interface moderne trois colonnes

Statut : implementation terminee et build Angular valide.

L'espace principal utilise maintenant trois zones :

- Barre latérale gauche : identité LocalNotebook AI, liste des notebooks,
  menu trois points, sources PDF et zone d'import.
- Zone centrale : conversation RAG et lecteur PDF côte à côte.
- Barre latérale droite : outils IA avec icônes, couleurs distinctes,
  résumé, questions suggérées, QCM et fiches de révision.

Creation des notebooks :

- Bouton `+` dans l'en-tête « Mes notebooks ».
- Modale avec nom obligatoire et description optionnelle.
- Chargement de plusieurs PDF avant ou pendant la création.
- Bouton « Créer le notebook ».
- Ajout du notebook créé dans la liste latérale gauche.

Options des notebooks :

- Menu trois points sur chaque notebook.
- Renommage avec nom et description.
- Suppression avec confirmation.

Styles principaux :

- Palette violette pour l'identité principale.
- Fond clair, cartes arrondies et ombres légères.
- Icônes SVG locales sans dépendance supplémentaire.
- Mise en page responsive sur écrans intermédiaires.

### Etape 10 - Visualisation dynamique des documents

Statut : implementation terminee et validee dans Chrome.

Comportement attendu :

- Aucun PDF n'est ouvert automatiquement au chargement du notebook.
- Cliquer sur une source ouvre le lecteur dans la zone centrale droite.
- Cliquer sur une citation ouvre automatiquement le document et sa page.
- Cliquer sur la croix ferme le lecteur sans supprimer le document.
- Lorsque le lecteur est fermé, le panneau central reprend toute la largeur
  disponible pour le chat.

Validation navigateur :

- Au chargement initial, aucun PDF n'est affiché.
- Cliquer sur une source charge immédiatement son PDF.
- Le lecteur dispose d'une barre avec titre, nombre de pages et bouton de fermeture.
- Cliquer sur la fermeture masque entièrement le lecteur.
- La zone centrale revient automatiquement sur une seule colonne pour le chat.

### Etape 11 - Benchmarks RAG

Statut : script reproductible execute.

Commande :

```powershell
cd C:\Users\CYBORG\OneDrive\Desktop\LocalNotebook-AI\desktop\backend
.\.venv\Scripts\python.exe tools\rag_benchmark.py --k "2,4,8" --context "6000,12000" --repetitions 3 --output rag-benchmark.json
```

Résultat enregistré dans `desktop/backend/rag-benchmark.json`.

Observations initiales :

- `k=2` à `k=4` reste proche en latence.
- `k=8` augmente systématiquement la recherche ChromaDB.
- La construction du contexte reste inférieure à 0,1 ms dans les mesures chaudes.
- Aucun passage n'a été tronqué dans les matrices testées.
- Le paramètre actuel `k=4` reste un compromis raisonnable entre qualité
  et latence, sans modification arbitraire.

### Etape 12 - Tests automatisés

Statut : backend, frontend et compilation Android valides.

Backend :

```powershell
cd C:\Users\CYBORG\OneDrive\Desktop\LocalNotebook-AI\desktop\backend
.\.venv\Scripts\python.exe -m pytest app/api/test_chat.py app/api/test_notebook_tools.py app/rag/test_rag_service.py app/rag/test_retriever.py -q
```

Résultat : 6 tests réussis.

Frontend :

```powershell
cd C:\Users\CYBORG\OneDrive\Desktop\LocalNotebook-AI\desktop\frontend
npm test -- --watch=false
```

Résultat : 2 tests réussis.

Android :

```powershell
cd C:\Users\CYBORG\OneDrive\Desktop\LocalNotebook-AI\android
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon
```

Résultat : 5 tests Android réussis, APK debug généré, connexion API,
flux SSE sans contexte et chat RAG avec LLM vérifiés sur émulateur.

### Etape 13 - Optimisation GPU llama.cpp

Statut : GPU offloading confirmé.

Script reproductible :

```powershell
cd C:\Users\CYBORG\OneDrive\Desktop\LocalNotebook-AI
.\tools\start_llama_gpu.ps1 -GpuLayers 99 -ContextSize 4096
```

Validation RTX 5060 Laptop GPU :

- VRAM totale : 8151 MiB.
- VRAM utilisée après chargement : 3053 MiB.
- Serveur actif sur `127.0.0.1:8080`.
- Qwen3-4B Q4_K_M chargé avec contexte 4096.
- `-ngl 99` configure l'offload maximal disponible.

## Pistes apres stabilisation

1. Valider l'import/ouverture de PDF depuis Android et ajouter des tests
   Compose instrumentés.
2. Comparer différentes tailles de chunks et valeurs MMR avec des critères
   de pertinence vérifiés, sans modifier les valeurs de production sans preuve.
3. Envisager une interface de supervision des benchmarks si elle devient
   nécessaire au flux de travail.

## Architecture resumee

- Backend : FastAPI, SQLAlchemy, SQLite, ChromaDB, LangChain.
- Embeddings : `intfloat/multilingual-e5-small`.
- LLM : Qwen3-4B Q4_K_M via llama.cpp.
- Frontend : Angular, SSR, RxJS, `ngx-extended-pdf-viewer`.
- RAG : extraction PDF, chunks, embeddings, MMR, contexte cite.

## Commandes de validation

Depuis `desktop/frontend` :

```powershell
npm run build
npm run serve:ssr:localnotebook-ui
```

Depuis `desktop/backend` :

```powershell
.\\.venv\\Scripts\\python.exe -m compileall -q app
.\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```