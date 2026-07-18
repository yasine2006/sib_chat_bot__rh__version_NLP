"""
setup_chroma.py — Chroma Vector DB Setup for SIB Chatbot RH
Y-dir: initialize collection, ingest policy documents
"""

import os
from typing import List, Dict
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter

# ── Config ───────────────────────────────────────────────────
CHROMA_HOST = os.getenv("CHROMA_HOST", "chroma")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
COLLECTION_NAME = "hr_policies"


def get_embeddings():
    """Y-dir embeddings model."""
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"}
    )


def get_vectorstore():
    """Y-dir Chroma vectorstore."""
    embeddings = get_embeddings()
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        host=CHROMA_HOST,
        port=CHROMA_PORT
    )


def split_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[str]:
    """Y-dir text splitting."""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " "]
    )
    return text_splitter.split_text(text)


def ingest_policy(
    title: str,
    content: str,
    metadata: Dict = None
):
    """
    Y-dir ingest l-policy document f Chroma.
    Metadata: visibility, language, source, etc.
    """
    vectorstore = get_vectorstore()

    # Default metadata
    if metadata is None:
        metadata = {}
    
    metadata.update({
        "title": title,
        "type": "policy",
        "visibility": "public"  # Default: public
    })

    # Split text
    chunks = split_text(content)
    
    # Prepare documents
    documents = []
    metadatas = []
    for i, chunk in enumerate(chunks):
        doc_metadata = metadata.copy()
        doc_metadata["chunk_index"] = i
        doc_metadata["total_chunks"] = len(chunks)
        documents.append(chunk)
        metadatas.append(doc_metadata)

    # Upsert to Chroma
    vectorstore.add_texts(
        texts=documents,
        metadatas=metadatas
    )

    print(f"✅ Ingested '{title}' with {len(chunks)} chunks")


def ingest_sample_policies():
    """Y-dir ingest l-sample policies bach n-dir test."""
    
    # Policy 1: Congé annuel
    ingest_policy(
        title="Politique de congé annuel",
        content="""
        Politique de congé annuel - SIB
        
        1. Droit annuel:
        - Chaque employé a droit à 22 jours de congé par an
        - Les jours non pris sont reportés (max 5 jours)
        
        2. Demande de congé:
        - La demande doit être faite 15 jours à l'avance
        - Validation par le manager direct
        - Confirmation par les RH
        
        3. Congé maladie:
        - Justificatif médical obligatoire
        -|max 3 jours sans justificatif
        - Solde maladie: 15 jours/an
        
        4. Congé de maternité:
        - 14 semaines payées
        - 42 jours pour cas spéciaux
        
        5. Congé sans solde:
        - Sur demande exceptionnelle
        - Validation de la direction
        """,
        metadata={
            "language": "fr",
            "department": "all",
            "visibility": "public"
        }
    )

    # Policy 2: Congé maladie
    ingest_policy(
        title="Politique de congé maladie",
        content="""
        Politique de congé maladie - SIB
        
        1. Justificatif médical:
        - Obligatoire dès le premier jour
        - Délai de remise: 48 heures
        
        2. Solde maladie:
        - 15 jours payés par an
        - Non reportable
        
        3. Arrêt maladie:
        - Indemnités journalières après 3 jours
        - Conservation du poste pendant 90 jours
        
        4. Cas exceptionnels:
        - Maladie chronique: aménagement possible
        - Cancer: disposition spéciale
        """,
        metadata={
            "language": "fr",
            "department": "all",
            "visibility": "public"
        }
    )

    # Policy 3: Politique de salaire
    ingest_policy(
        title="Politique de rémunération",
        content="""
        Politique de rémunération - SIB
        
        1. Salaire de base:
        - Fixé selon l'échelle salariale
        - Révision annuelle possible
        
        2. Primes:
        - Prime de rendement: 10-20% du salaire base
        - Prime de panier: 200 DH/mois
        - Prime de transport: 300 DH/mois
        
        3. Indemnités:
        - Indemnité de zone: variable
        - Prime de risque: 10-15%
        
        4. Paiement:
        - Virement bancaire le 28 de chaque mois
        - Bulletins de paie accessibles en ligne
        """,
        metadata={
            "language": "fr",
            "department": "all",
            "visibility": "public"
        }
    )

    # Policy 4: Règlement intérieur
    ingest_policy(
        title="Règlement intérieur",
        content="""
        Règlement intérieur - SIB
        
        1. Horaires de travail:
        - 8h00 - 17h00 (lundi au vendredi)
        - Pause déjeuner: 12h00 - 13h00
        
        2. Retards:
        - Tolérance: 15 minutes
        - Au-delà: retenue sur salaire
        
        3. Absences:
        - Justificatif obligatoire
        - 3 absences injustifiées = avertissement
        
        4. Code vestimentaire:
        - Tenue professionnelle
        - Badge obligatoire
        
        5. Utilisation des ressources:
        - Internet: usage professionnel uniquement
        - Téléphones: usage modéré
        """,
        metadata={
            "language": "fr",
            "department": "all",
            "visibility": "public"
        }
    )

    print("✅ Sample policies ingested!")


def search_policies(
    query: str,
    visibility: str = "public",
    limit: int = 3
):
    """Y-dir semantic search f policies."""
    vectorstore = get_vectorstore()
    
    results = vectorstore.similarity_search_with_score(
        query,
        k=limit,
        filter={"visibility": visibility}
    )
    
    return [
        {
            "content": doc.page_content,
            "metadata": doc.metadata,
            "score": score
        }
        for doc, score in results
    ]


# ── Main ─────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🚀 Setting up Chroma Vector DB...")
    
    # Ingest sample policies
    ingest_sample_policies()
    
    # Test search
    results = search_policies("congé de maternité")
    print("\n🔍 Search results for 'congé de maternité':")
    for r in results:
        print(f"  - {r['metadata']['title']} (score: {r['score']:.2f})")
