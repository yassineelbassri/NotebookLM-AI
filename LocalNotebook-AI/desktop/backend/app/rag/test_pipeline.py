
import argparse

from app.rag.indexer import index_pdf
from app.rag.retriever import search_documents


def main():
    parser = argparse.ArgumentParser(
        description="Test du moteur RAG LocalNotebook AI"
    )

    parser.add_argument(
        "--pdf",
        required=True,
        help="Chemin du fichier PDF à indexer"
    )

    parser.add_argument(
        "--question",
        required=True,
        help="Question à poser sur le document"
    )

    args = parser.parse_args()

    print("\n===== INDEXATION DU DOCUMENT =====")

    result = index_pdf(
        pdf_path=args.pdf,
        notebook_id="test-notebook"
    )

    print(result)

    print("\n===== RECHERCHE DOCUMENTAIRE =====")

    documents = search_documents(
        question=args.question,
        notebook_id="test-notebook",
        k=4
    )

    for index, document in enumerate(documents, start=1):
        print(f"\n--- Résultat {index} ---")
        print("Document :", document.metadata.get("file_name"))
        print("Page :", document.metadata.get("page_number"))
        print("Contenu :")
        print(document.page_content[:1000])


if __name__ == "__main__":
    main()