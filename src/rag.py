"""RAG documental de PORTAM & Asociados.

Indexa el corpus de `data/` en ChromaDB y devuelve fragmentos citables con su fuente.

Diseño:
- Troceado por encabezados Markdown para conservar la estructura artículo/apartado.
- Metadatos por fragmento: `fuente`, `rama`, sección y `chunk_idx`.
- Reindexado incremental mediante hash del corpus (`.chroma_db/.corpus_hash`).
- Respaldo léxico determinista si no hay API key, no hay corpus o falla el vector store.

Uso CLI:
    python -m src.rag --consulta "despido disciplinario sin carta"
    python -m src.rag --forzar
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import re
import shutil
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

load_dotenv()

logger = logging.getLogger("portam.rag")
# Sin handler por defecto: los avisos de recuperación del índice no ensucian la consola.
# El propio resultado de la búsqueda indica si se usó el respaldo léxico.
logger.addHandler(logging.NullHandler())
logger.propagate = False

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = BASE_DIR / ".chroma_db"
COLLECTION_NAME = "portam_normativa_juridica"
EXTENSIONES = {".md", ".txt"}

# Cliente único por proceso: abrir varios clientes sobre el mismo índice persistente
# provoca errores de conexión ("Could not connect to tenant default_tenant").
_VECTORSTORE: Chroma | None = None


def _get_embeddings() -> OpenAIEmbeddings | None:
    """Embeddings vía OpenRouter. Devuelve None si no hay clave (modo léxico)."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        return None
    model_name = os.getenv("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small")
    return OpenAIEmbeddings(
        model=model_name,
        api_key=api_key,
        base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        check_embedding_ctx_length=False,
    )


def _iter_documentos() -> list[Path]:
    if not DATA_DIR.exists():
        return []
    return sorted(
        ruta
        for ruta in DATA_DIR.rglob("*")
        if ruta.is_file() and ruta.suffix.lower() in EXTENSIONES
    )


def _cargar_documentos_base() -> list[Document]:
    """Lee .md y .txt de data/ y los trocea conservando la estructura de encabezados."""
    archivos = _iter_documentos()
    if not archivos:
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

        for idx, chunk in enumerate(text_splitter.split_documents(secciones)):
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
        h.update(str(sorted(d.metadata.items())).encode("utf-8"))
        h.update(b"\n")
        h.update(d.page_content.encode("utf-8"))
    return h.hexdigest()


def _get_vectorstore(embeddings: OpenAIEmbeddings) -> Chroma:
    """Devuelve el cliente Chroma del proceso (uno solo, reutilizado)."""
    global _VECTORSTORE
    if _VECTORSTORE is None:
        _VECTORSTORE = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(CHROMA_DIR),
        )
    return _VECTORSTORE


def indexar_base_documental(forzar: bool = False) -> int:
    """Indexa data/ en ChromaDB. Devuelve el número de fragmentos activos (0 si no hay corpus)."""
    global _VECTORSTORE

    docs = _cargar_documentos_base()
    if not docs:
        return 0

    embeddings = _get_embeddings()
    if embeddings is None:
        raise ValueError(
            "No se puede indexar sin OPENROUTER_API_KEY. "
            "Añádela al .env o usa el modo de respaldo léxico."
        )

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    hash_actual = _hash_documentos(docs)
    hash_file = CHROMA_DIR / ".corpus_hash"

    if not forzar and hash_file.exists() and hash_file.read_text(encoding="utf-8").strip() == hash_actual:
        try:
            total = _get_vectorstore(embeddings)._collection.count()
            if total > 0:
                return total
            corrupto = True
        except Exception as exc:  # noqa: BLE001 - índice ilegible: se reconstruye entero
            logger.warning("Índice Chroma ilegible (%s); se reconstruye.", exc)
            corrupto = True
    else:
        corrupto = False

    # Si el índice no se puede leer, se elimina el directorio y se crea de cero. Si solo está
    # desactualizado, basta con borrar la colección mediante el wrapper de LangChain.
    _VECTORSTORE = None
    if corrupto:
        shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    if not corrupto:
        try:
            _get_vectorstore(embeddings).delete_collection()
        except Exception:  # noqa: BLE001 - la colección puede no existir
            pass
        _VECTORSTORE = None

    ids = [
        hashlib.md5(
            f"{d.metadata.get('fuente')}|{d.metadata.get('chunk_idx')}|"
            f"{d.page_content[:60]}|{i}".encode("utf-8")
        ).hexdigest()
        for i, d in enumerate(docs)
    ]

    def _crear_indice() -> Chroma:
        return Chroma.from_documents(
            documents=docs,
            embedding=embeddings,
            collection_name=COLLECTION_NAME,
            persist_directory=str(CHROMA_DIR),
            ids=ids,
        )

    try:
        _VECTORSTORE = _crear_indice()
    except Exception as exc:  # noqa: BLE001 - índice corrupto: reconstrucción desde cero
        logger.warning("No se pudo crear el índice (%s); se reinicia el directorio.", exc)
        _VECTORSTORE = None
        shutil.rmtree(CHROMA_DIR, ignore_errors=True)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _VECTORSTORE = _crear_indice()

    hash_file.write_text(hash_actual, encoding="utf-8")
    return len(docs)


def _busqueda_lexica_fallback(consulta: str, k: int = 4, rama: str = "") -> str:
    """Respaldo determinista por coincidencia de términos (sin embeddings)."""
    if not DATA_DIR.exists():
        return "No existen documentos en data/ ni índice vectorial disponible."

    terminos = [t.lower() for t in re.findall(r"\w{4,}", consulta)]
    if not terminos:
        return "Consulta demasiado corta para buscar en la base documental."

    candidatos: list[tuple[int, str, str]] = []
    for ruta in _iter_documentos():
        if rama:
            rel_parts = ruta.relative_to(DATA_DIR).parts
            if (rel_parts[0] if len(rel_parts) > 1 else "general") != rama:
                continue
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
    partes = [
        f"### Fuente: {fuente} (coincidencias: {score})\n{frag}"
        for score, fuente, frag in candidatos[:k]
    ]
    return "\n\n---\n\n".join(partes)


def buscar_en_base_documental(consulta: str, k: int = 4, rama: str = "") -> str:
    """Devuelve fragmentos del corpus relevantes para `consulta`, con su fuente.

    Args:
        consulta: texto libre del abogado.
        k: número máximo de fragmentos.
        rama: carpeta de primer nivel de data/ por la que filtrar (p. ej. "derecho_laboral").
    """
    embeddings = _get_embeddings()
    if embeddings is None:
        return _busqueda_lexica_fallback(consulta, k=k, rama=rama)

    try:
        if indexar_base_documental(forzar=False) == 0:
            return _busqueda_lexica_fallback(consulta, k=k, rama=rama)

        vectorstore = _get_vectorstore(embeddings)
        filtro = {"rama": rama} if rama else None
        resultados = vectorstore.similarity_search(consulta, k=k, filter=filtro)
        if not resultados:
            return _busqueda_lexica_fallback(consulta, k=k, rama=rama)

        formateados: list[str] = []
        for idx, doc in enumerate(resultados, start=1):
            meta = doc.metadata or {}
            fuente = meta.get("fuente", "desconocida")
            rama_doc = meta.get("rama", "general")
            seccion = (
                meta.get("articulo_o_apartado")
                or meta.get("capitulo_o_seccion")
                or meta.get("titulo")
                or ""
            )
            cabecera = f"[{idx}] Fuente: `{fuente}` | Rama: `{rama_doc}`"
            if seccion:
                cabecera += f" | Sección: `{seccion}`"
            formateados.append(f"{cabecera}\n{doc.page_content.strip()}")

        return "\n\n---\n\n".join(formateados)
    except Exception as exc:  # noqa: BLE001 - el respaldo debe ser siempre posible
        logger.warning("Búsqueda vectorial no disponible (%s); se usa respaldo léxico.", exc)
        fallback = _busqueda_lexica_fallback(consulta, k=k, rama=rama)
        return (
            "(Aviso: búsqueda vectorial no disponible; resultados de respaldo léxico.)"
            f"\n\n{fallback}"
        )


def estado_indice() -> dict[str, int]:
    """Resumen del corpus para scripts de verificación y para la interfaz."""
    docs = _cargar_documentos_base()
    return {
        "documentos": len(_iter_documentos()),
        "fragmentos": len(docs),
        "indexado": CHROMA_DIR.exists() and (CHROMA_DIR / ".corpus_hash").exists(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Indexación y prueba del RAG de PORTAM & Asociados.")
    parser.add_argument("--forzar", action="store_true", help="Reindexar desde cero aunque no haya cambios.")
    parser.add_argument("--consulta", type=str, default="", help="Consulta de prueba tras indexar.")
    parser.add_argument("--rama", type=str, default="", help="Filtrar por rama (carpeta de data/).")
    args = parser.parse_args()

    n = indexar_base_documental(forzar=args.forzar)
    print(f"Fragmentos indexados / activos en ChromaDB: {n}")

    if args.consulta:
        print("\n--- RESULTADOS DE BÚSQUEDA ---")
        print(buscar_en_base_documental(args.consulta, rama=args.rama))
