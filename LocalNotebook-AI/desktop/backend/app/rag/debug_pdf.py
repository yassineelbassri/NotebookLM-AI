import argparse
from pathlib import Path
from langchain_community.document_loaders import PyMuPDFLoader
from app.rag.text_cleaner import clean_pdf_documents

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    args = parser.parse_args()

    pdf_path = Path(args.pdf)

    loader = PyMuPDFLoader(str(pdf_path))
    original_documents = loader.load()

    cleaned_documents = clean_pdf_documents(original_documents)

    print("\n========== DIAGNOSTIC DU NETTOYAGE ==========")
    print("Fichier :", pdf_path.name)
    print("Pages originales :", len(original_documents))
    print("Pages conservées :", len(cleaned_documents))

    for index, document in enumerate(cleaned_documents[:10], start=1):
        page = document.metadata.get("page", 0) + 1

    print("\n" + "=" * 65)
    print(f"PAGE PDF : {page}")
    print("Caractères après nettoyage :", len(document.page_content))
    print("-" * 65)
    print(document.page_content[:1500])

if __name__ == "__main__":
    main()