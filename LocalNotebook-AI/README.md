# LocalNotebook AI — Desktop

LocalNotebook AI est une application Desktop locale inspirée de NotebookLM. Elle permet d'organiser des documents PDF dans des notebooks, de poser des questions sur leur contenu et d'obtenir des réponses générées par un modèle de langage local, accompagnées de sources et de références aux pages.

> **Périmètre de ce dépôt :** cette documentation couvre exclusivement la version Desktop (backend FastAPI et frontend Angular).

## Fonctionnalités

- Gestion des notebooks.
- Importation et consultation des documents PDF.
- Extraction du texte et conservation des numéros de pages.
- Découpage des documents en chunks avec chevauchement.
- Génération d'embeddings multilingues.
- Indexation et recherche sémantique avec ChromaDB.
- Récupération de passages pertinents avec recherche vectorielle et MMR.
- Génération de réponses à partir du contexte documentaire avec un LLM local.
- Retour des sources, des noms de fichiers et des pages utilisées.
- API REST avec FastAPI.
- Interface Web Desktop développée avec Angular.
- Exécution locale, sans dépendance obligatoire à une API LLM cloud.

## Architecture

```text
LocalNotebook-AI/
├── desktop/
│   ├── backend/             # API, pipeline RAG, base de données et accès LLM
│   │   ├── app/
│   │   │   ├── api/
│   │   │   ├── llm/
│   │   │   ├── rag/
│   │   │   └── schemas/
│   │   └── ...
│   └── frontend/            # Interface Angular
│       └── src/
└── README.md
```

### Backend

- Python 3.12+
- FastAPI
- SQLAlchemy et SQLite pour les données applicatives
- ChromaDB pour l'indexation vectorielle
- LangChain pour les composants RAG
- Sentence Transformers pour les embeddings
- HTTPX pour communiquer avec le serveur LLM local
- llama.cpp pour l'inférence locale

### Frontend

- Angular 22
- TypeScript
- SCSS
- RxJS
- `ngx-extended-pdf-viewer` pour l'affichage des PDF

### Modèles IA

Configuration utilisée pendant le développement :

| Composant | Modèle / technologie |
|---|---|
| Embeddings | `intfloat/multilingual-e5-small` |
| LLM Desktop | Qwen3-4B, GGUF Q4_K_M |
| Serveur d'inférence | llama.cpp |
| Base vectorielle | ChromaDB |

Le modèle GGUF et les poids d'embeddings sont des ressources volumineuses. Ils ne doivent généralement pas être versionnés dans Git. Téléchargez-les séparément et configurez leurs chemins dans l'application.

## Prérequis

- Windows 11 (environnement de développement actuel)
- Python 3.12 ou version compatible avec les dépendances du backend
- Node.js et npm compatibles avec Angular 22
- Git
- Un serveur llama.cpp compatible avec l'API OpenAI, lancé localement
- Les fichiers des modèles IA nécessaires

Les performances d'inférence dépendent du processeur, de la mémoire vive et du GPU disponibles.

## Installation

Les commandes suivantes sont données pour PowerShell depuis la racine du dépôt.

### 1. Backend

```powershell
cd .\desktop\backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si le dépôt ne contient pas encore de `requirements.txt`, générez-le depuis l'environnement de développement validé :

```powershell
pip freeze > requirements.txt
```

Configurez ensuite les chemins des modèles, la base de données et l'adresse du serveur llama.cpp selon les paramètres utilisés par le projet.

Démarrer l'API :

```powershell
python -m uvicorn app.main:app --reload
```

API locale :

```text
http://127.0.0.1:8000
```

Documentation interactive FastAPI :

```text
http://127.0.0.1:8000/docs
```

### 2. Serveur LLM local

Démarrez llama.cpp avec le modèle GGUF Qwen3-4B Q4_K_M présent sur votre machine.

Le serveur doit être accessible à l'adresse configurée par le client LLM du backend. Dans l'environnement de développement utilisé, l'adresse était :

```text
http://127.0.0.1:8080
```

Le nom de modèle utilisé par le client est :

```text
local-qwen3
```

Adaptez la commande de lancement, le chemin du modèle et les options GPU à votre installation de llama.cpp et à votre matériel.

### 3. Frontend Angular

Dans un autre terminal PowerShell :

```powershell
cd .\desktop\frontend

npm install
npx ng serve
```

Interface locale :

```text
http://localhost:4200
```

Lancez le backend et le serveur LLM avant d'envoyer des questions depuis l'interface.

## API principale

Les routes disponibles dans le backend comprennent notamment :

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/api/notebooks` | Lister les notebooks |
| `POST` | `/api/chat` | Poser une question sur un notebook |
| `POST` | `/api/notebooks/{notebook_id}/documents` | Importer un PDF |
| `GET` | `/api/notebooks/{notebook_id}/documents` | Lister les documents |
| `GET` | `/api/notebooks/{notebook_id}/documents/{document_id}` | Consulter les informations d'un document |
| `GET` | `/api/notebooks/{notebook_id}/documents/{document_id}/file` | Récupérer le PDF |
| `DELETE` | `/api/notebooks/{notebook_id}/documents/{document_id}` | Supprimer un document |

Les routes de gestion des notebooks et les schémas exacts sont définis dans le code FastAPI. Consultez `/docs` pour la spécification réellement exposée par l'instance.

## Pipeline RAG

Le pipeline documentaire suit les étapes suivantes :

1. L'utilisateur importe un PDF dans un notebook.
2. Le backend extrait le texte en conservant les informations de page.
3. Le texte est découpé en chunks.
4. `multilingual-e5-small` calcule les embeddings des passages.
5. Les vecteurs et leurs métadonnées sont enregistrés dans ChromaDB.
6. La question de l'utilisateur est transformée en embedding avec le préfixe `query:`.
7. ChromaDB récupère les passages pertinents.
8. Le constructeur de contexte prépare les extraits et leurs références.
9. Le backend transmet la question et le contexte au LLM local.
10. La réponse et les sources sont retournées à l'interface.

Paramètres de développement déjà utilisés :

- Taille des chunks : 700 caractères
- Chevauchement : 100 caractères
- Recherche MMR : `k=4`, `fetch_k=20`, `lambda_mult=0.5`
- Limite de contexte : 12 000 caractères
- Température : 0.3
- Maximum de génération configuré : 800 tokens

Ces paramètres sont configurables et peuvent évoluer selon les résultats des tests.

## Configuration et données locales

Les bases de données, index ChromaDB, documents importés, modèles, caches et fichiers temporaires sont des données d'exécution. Ils ne doivent pas être considérés comme du code source.

Avant de publier le dépôt :

- Ne versionnez pas les environnements virtuels (`.venv`).
- Ne versionnez pas `node_modules` ni les dossiers `dist`.
- Ne versionnez pas les bases SQLite contenant des données personnelles.
- Ne versionnez pas les index ChromaDB locaux.
- Ne versionnez pas les modèles GGUF ou ONNX volumineux.
- Ne publiez aucune clé, aucun mot de passe ni fichier `.env` contenant des secrets.

Utilisez un fichier `.env.example` avec des valeurs fictives si des variables d'environnement sont nécessaires.

## État du développement

Éléments déjà réalisés et testés pendant le développement :

- Backend FastAPI opérationnel.
- Importation et indexation de PDF.
- Stockage vectoriel ChromaDB.
- Pipeline de question-réponse RAG testé avec Qwen3-4B local.
- Retour de réponses avec sources et numéros de pages.
- Interface Angular connectée à l'API.
- Chargement de plusieurs documents dans un notebook.
- Endpoint de récupération des PDF.

### Points encore en cours

- Stabilisation du composant PDF Viewer Angular et résolution des erreurs liées à `ngx-extended-pdf-viewer`, SSR et `requestAnimationFrame`.
- Optimisation et mesure détaillée de la latence du pipeline RAG.
- Mise en place du streaming des réponses du LLM jusqu'à l'interface.
- Amélioration continue de l'expérience utilisateur.

## Contribution et développement

1. Créez une branche pour votre modification.
2. Gardez les changements isolés et testables.
3. Ne commitez pas les modèles ni les données locales.
4. Vérifiez le backend et le frontend avant de soumettre une modification.
5. Documentez les nouvelles variables de configuration et les dépendances.

## Licence

Aucune licence n'est déclarée ici. Ajoutez un fichier `LICENSE` après avoir choisi explicitement les conditions de réutilisation et de distribution du projet.
