
import re
import unicodedata

from langchain_core.documents import Document


def normalize_pdf_text(text: str) -> str:
    """
    Normalise le texte extrait d'un document.

    Cette fonction préserve le contenu et sa structure générale.
    Elle ne supprime ni les lignes répétées ni les nombres.
    """

    if not isinstance(text, str):
        return ""

    # 1. Normalisation Unicode.
    text = unicodedata.normalize("NFKC", text)

    # 2. Normalisation des retours à la ligne.
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # 3. Remplacement des espaces spéciaux.
    text = text.replace("\u00a0", " ")
    text = text.replace("\u202f", " ")

    # 4. Suppression des caractères invisibles
    # susceptibles de perturber la recherche.
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)

    # 5. Correction des accents mal extraits des PDF.
    accent_maps = {
        "acute": {
            "a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú",
            "A": "Á", "E": "É", "I": "Í", "O": "Ó", "U": "Ú",
        },
        "grave": {
            "a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù",
            "A": "À", "E": "È", "I": "Ì", "O": "Ò", "U": "Ù",
        },
        "circumflex": {
            "a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û",
            "A": "Â", "E": "Ê", "I": "Î", "O": "Ô", "U": "Û",
        },
        "diaeresis": {
            "a": "ä", "e": "ë", "i": "ï", "o": "ö", "u": "ü",
            "A": "Ä", "E": "Ë", "I": "Ï", "O": "Ö", "U": "Ü",
        },
    }

    accent_patterns = {
        "acute": r"[´\u0301]",
        "grave": r"[`\u0300]",
        "circumflex": r"[\^\u0302]",
        "diaeresis": r"[¨\u0308]",
    }

    for accent_type, pattern in accent_patterns.items():
        mapping = accent_maps[accent_type]

        def replace_accent(match):
            vowel = match.group(1)
            return mapping.get(vowel, vowel)

        # Certains extracteurs PDF placent l'accent
        # avant la voyelle avec un espace intermédiaire.
        text = re.sub(
            r"\s*" + pattern + r"\s*([aeiouAEIOU])",
            replace_accent,
            text
        )

    # 6. Nettoyage des caractères de contrôle.
    text = "".join(
        char for char in text
        if char in "\n\t" or unicodedata.category(char) != "Cc"
    )

    # 7. Normalisation des espaces horizontaux.
    text = re.sub(r"[^\S\n]+", " ", text)

    # 8. Suppression des espaces en début et fin de ligne.
    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    text = "\n".join(lines)

    # 9. Limitation des lignes vides excessives.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def clean_pdf_documents(
    documents: list[Document]
) -> list[Document]:
    """
    Nettoie les documents sans supprimer les informations répétées.

    Les métadonnées originales sont conservées.
    Les pages identiques seront traitées séparément
    par le mécanisme de déduplication de l'indexeur.
    """

    if not documents:
        return []

    cleaned_documents = []

    for document in documents:

        cleaned_text = normalize_pdf_text(
            document.page_content
        )

        # Ne pas indexer une page réellement vide.
        if not cleaned_text:
            continue

        cleaned_documents.append(
            Document(
                page_content=cleaned_text,
                metadata=document.metadata.copy()
            )
        )

    return cleaned_documents