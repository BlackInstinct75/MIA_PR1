from __future__ import annotations

import argparse
import hashlib
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = BASE_DIR / ".chroma_db"
COLLECTION_NAME = "portam_normativa_juridica"


def _get_embeddings() -> OpenAIEmbeddings | None:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return None
    model_name = os.getenv("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small")
    return OpenAIEmbeddings(
        model=model_name,
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
    )


def _cargar_documentos_base() -> list[Document]:
    """Lee archivos .md y .txt dentro de data/ y los trocea conservando estructura."""
    if not DATA_DIR.exists():
        return []

    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "titulo"),
            ("##", "capitulo_o_seccion"),
            ("###", "articulo_o_apartado"),
        ],
        strip_headers=False,
    )
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1100,
        chunk_overlap=180,
        separators=["\n\n", "\n", ". ", " "],
    )

    documentos_finales: list[Document] = []
    archivos = sorted(list(DATA_DIR.rglob("*.md")) + list(DATA_DIR.rglob("*.txt")))

    for ruta in archivos:
        raw_text = ruta.read_text(encoding="utf-8").strip()
        if not raw_text:
            continue

        rel_parts = ruta.relative_to(DATA_DIR).parts
        rama = rel_parts[0] if len(rel_parts) > 1 else "general"

        if ruta.suffix.lower() == ".md":
            secciones = header_splitter.split_text(raw_text)
        else:
            secciones = [Document(page_content=raw_text)]

        chunks = text_splitter.split_documents(secciones)
        for idx, chunk in enumerate(chunks):
            meta = dict(chunk.metadata or {})
            meta.update(
                {
                    "fuente": str(ruta.relative_to(BASE_DIR)).replace("\\", "/"),
                    "rama": rama,
                    "chunk_idx": idx,
                }
            )
            documentos_finales.append(Document(page_content=chunk.page_content, metadata=meta))

    return documentos_finales


def _hash_documentos(docs: list[Document]) -> str:
    h = hashlib.sha256()
    for d in docs:
        h.update(str(d.metadata).encode("utf-8"))
        h.update(b"\n")
        h.update(d.page_content.encode("utf-8"))
    return h.hexdigest()


def indexar_base_documental(forzar: bool = False) -> int:
    """Indexa los documentos de data/ en ChromaDB y devuelve el número de chunks indexados."""
    docs = _cargar_documentos_base()
    if not docs:
        return 0

    embeddings = _get_embeddings()
    if embeddings is None:
        raise ValueError("No se puede indexar en ChromaDB sin OPENROUTER_API_KEY configurada.")

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    hash_actual = _hash_documentos(docs)
    hash_file = CHROMA_DIR / ".corpus_hash"

    if not forzar and hash_file.exists() and CHROMA_DIR.exists():
        if hash_file.read_text(encoding="utf-8").strip() == hash_actual:
            vectorstore = Chroma(
                collection_name=COLLECTION_NAME,
                embedding_function=embeddings,
                persist_directory=str(CHROMA_DIR),
            )
            return vectorstore._collection.count()

    # Reinicio limpio si se reindexa para evitar duplicados
    if CHROMA_DIR.exists():
        for item in CHROMA_DIR.iterdir():
            if item.is_file():
                item.unlink()
            elif item.is_dir():
                for sub in sorted(item.rglob("*"), reverse=True):
                    if sub.is_file():
                        sub.unlink()
                    elif sub.is_dir():
                        sub.rmdir()
                item.rmdir()
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    ids = [
        hashlib.md5(f"{d.metadata.get('fuente')}_{d.metadata.get('chunk_idx')}_{d.page_content[:60]}".encode("utf-8")).hexdigest()
        for d in docs
    ]

    vectorstore = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=str(CHROMA_DIR),
        ids=ids,
    )
    hash_file.write_text(hash_actual, encoding="utf-8")
    return len(docs)


def _busqueda_lexica_fallback(consulta: str, k: int = 4) -> str:
    """Respaldo local por coincidencia de términos si no hay API key o índice vectorial."""
    if not DATA_DIR.exists():
        return "No existen documentos en data/ ni índice vectorial disponible."

    terminos = [t.lower() for t in re.findall(r"\w{4,}", consulta)]
    if not terminos:
        return "Consulta demasiado corta para buscar en la base documental."

    candidatos: list[tuple[int, str, str]] = []
    for ruta in sorted(list(DATA_DIR.rglob("*.md")) + list(DATA_DIR.rglob("*.txt"))):
        texto = ruta.read_text(encoding="utf-8")
        bloques = [b.strip() for b in re.split(r"\n(?=#{1,3}\s+)", texto) if b.strip()]
        for bloque in bloques:
            b_lower = bloque.lower()
            puntuacion = sum(b_lower.count(term) for term in terminos)
            if puntuacion > 0:
                fuente = str(ruta.relative_to(BASE_DIR)).replace("\\", "/")
                candidatos.append((puntuacion, fuente, bloque[:1200]))

    if not candidatos:
        return "No se encontraron fragmentos relevantes en data/ para esta consulta."

    candidatos.sort(key=lambda x: x[0], reverse=True)
    partes = []
    for score, fuente, frag in candidatos[:k]:
        partes.append(f"### Fuente: {fuente} (coincidencias: {score})\n{frag}")
    return "\n\n---\n\n".join(partes)


def buscar_en_base_documental(consulta: str, k: int = 4) -> str:
    """Busca fragmentos normativos y criterios internos relevantes para la consulta."""
    embeddings = _get_embeddings()
    if embeddings is None:
        return _busqueda_lexica_fallback(consulta, k=k)

    try:
        total_chunks = indexar_base_documental(forzar=False)
        if total_chunks == 0:
            return _busqueda_lexica_fallback(consulta, k=k)

        vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(CHROMA_DIR),
        )
        resultados = vectorstore.similarity_search(consulta, k=k)
        if not resultados:
            return _busqueda_lexica_fallback(consulta, k=k)

        formateados: list[str] = []
        for idx, doc in enumerate(resultados, start=1):
            meta = doc.metadata or {}
            fuente = meta.get("fuente", "desconocida")
            rama = meta.get("rama", "general")
            seccion = meta.get("articulo_o_apartado") or meta.get("capitulo_o_seccion") or meta.get("titulo") or ""
            cabecera = f"[{idx}] Fuente: `{fuente}` | Rama: `{rama}`"
            if seccion:
                cabecera += f" | Sección: `{seccion}`"
            formateados.append(f"{cabecera}\n{doc.page_content.strip()}")

        return "\n\n---\n\n".join(formateados)
    except Exception as exc:
        fallback = _busqueda_lexica_fallback(consulta, k=k)
        return f"(Aviso RAG: usando respaldo léxico tras error '{exc}')\n\n{fallback}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Indexación y prueba del RAG de PORTAM & Asociados.")
    parser.add_argument("--forzar", action="store_true", help="Reindexar desde cero aunque no haya cambios.")
    parser.add_argument("--consulta", type=str, default="", help="Consulta de prueba tras indexar.")
    args = parser.parse_args()

    n = indexar_base_documental(forzar=args.forzar)
    print(f"Chunks indexados / activos en ChromaDB: {n}")

    if args.consulta:
        print("\n--- RESULTADOS DE BÚSQUEDA ---")
        print(buscar_en_base_documental(args.consulta))