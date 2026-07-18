"""
rag_chain.py — LangChain RAG Chain for SIB Chatbot RH
Kay-dir: prompt assembly → retriever → Gemini → output
"""

import os
from typing import Optional
from dataclasses import dataclass

# LangChain imports
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from langchain.memory import ConversationBufferMemory

# Security
from security_context import SecurityContext

# ── Config ───────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")


@dataclass
class RAGResult:
    text: str
    source: str
    confidence: float
    documents: list


class RAGChain:
    """RAG chain for HR policy questions."""

    def __init__(self):
        self.llm = None
        self.embeddings = None
        self.vectorstore = None
        self.chain = None
        self._initialized = False

    def initialize(self):
        """Initialize LLM, embeddings, vectorstore, and chain."""
        if self._initialized:
            return

        # 1. LLM (Gemini)
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=GEMINI_API_KEY,
            temperature=0.3,
            max_output_tokens=1024
        )

        # 2. Embeddings (Multilingual)
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"}
        )

        # 3. Vectorstore (Chroma)
        self.vectorstore = Chroma(
            collection_name="hr_policies",
            embedding_function=self.embeddings,
            host="chroma",
            port=8000
        )

        # 4. Prompt template
        prompt_template = """
        Nta howa assistant RH dyal SIB. Jib l-ma3loumat mn l-context dyal l-policy.
        
        Rules:
        - Goul l-ma3loumat b lougha dial l-mo3tamar
        - Ila ma 3ndek ch l-ma3loumat, goul "Ma 3ndek ch l-ma3loumat"
        - Ma dirch hallucination
        - Koun mouchkil
        
        Context: {context}
        
        Question: {question}
        
        Answer:
        """

        prompt = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )

        # 5. RAG chain
        self.chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": 3}
            ),
            return_source_documents=True,
            chain_type_kwargs={"prompt": prompt}
        )

        self._initialized = True
        print("✅ RAG Chain initialized!")

    def query(
        self,
        question: str,
        ctx: SecurityContext,
        lang: str = "fr"
    ) -> RAGResult:
        """
        Y-dir RAG query m3a security context filtering.
        """
        if not self._initialized:
            self.initialize()

        # Build metadata filter based on SecurityContext
        # Public policies are visible to all
        # Private policies are visible only to the owner
        filter_dict = {
            "$or": [
                {"visibility": "public"},
                {"owner_employee_id": ctx.matricule}
            ]
        }

        # Add scope-based filtering
        if ctx.can_view_org_data():
            # Org scope: can see everything
            filter_dict = {}
        elif ctx.can_view_team_data():
            # Team scope: can see public + team
            filter_dict = {
                "$or": [
                    {"visibility": "public"},
                    {"roles_allowed": {"$in": [ctx.role]}}
                ]
            }
        else:
            # Self scope: can see public + own
            filter_dict = {
                "$or": [
                    {"visibility": "public"},
                    {"owner_employee_id": ctx.matricule}
                ]
            }

        # Update retriever with filter
        self.chain.retriever.search_kwargs["filter"] = filter_dict

        # Query
        try:
            result = self.chain({"query": question})
            
            return RAGResult(
                text=result.get("result", "Ma n-jib-ch l-ma3loumat"),
                source="rag",
                confidence=0.8,  # Ghadi n-dirou ba3d
                documents=[doc.metadata for doc in result.get("source_documents", [])]
            )
        except Exception as e:
            return RAGResult(
                text=f"Khata: {str(e)}",
                source="error",
                confidence=0.0,
                documents=[]
            )


# Singleton
rag_chain = RAGChain()
