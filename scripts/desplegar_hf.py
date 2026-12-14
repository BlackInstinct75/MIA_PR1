"""Crea o actualiza el Space de Hugging Face y configura sus secretos.

Requisitos:
    HF_TOKEN en .env (permiso de escritura) y OPENROUTER_API_KEY.

Uso:
    python -m scripts.desplegar_hf --dry-run
    python -m scripts.desplegar_hf
    python -m scripts.desplegar_hf --nombre portam-asistente-juridico --privado

No imprime el valor de ningún secreto.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BASE_DIR / ".env")

IGNORAR = [
    ".venv/**",
    ".git/**",
    "**/__pycache__/**",
    "**/*.pyc",
    ".env",
    ".chroma_db/**",
    "informes_preliminares/*.md",
]

SECRETOS = [
    "OPENROUTER_API_KEY",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_HOST",
    "LANGFUSE_PROJECT_ID",
]

VARIABLES = [
    "OPENROUTER_MODEL",
    "OPENROUTER_BASE_URL",
    "OPENROUTER_EMBEDDING_MODEL",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Despliegue del Space en Hugging Face.")
    parser.add_argument(
        "--nombre",
        default=os.getenv("HF_SPACE_NAME", "portam-asistente-juridico"),
        help="Nombre del Space.",
    )
    parser.add_argument("--privado", action="store_true", help="Crear el Space privado.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo comprueba credenciales y muestra lo que se subiría.",
    )
    args = parser.parse_args()

    token = os.getenv("HF_TOKEN")
    if not token:
        raise SystemExit(
            "Falta HF_TOKEN en .env. Créalo en https://huggingface.co/settings/tokens "
            "(permiso de escritura) y añádelo como HF_TOKEN=... "
        )

    try:
        from huggingface_hub import HfApi
    except ImportError as exc:  # noqa: BLE001
        raise SystemExit("Falta huggingface_hub. Ejecuta: pip install -r requirements.txt") from exc

    api = HfApi(token=token)
    usuario = api.whoami()["name"]
    repo_id = f"{usuario}/{args.nombre}"
    url = f"https://huggingface.co/spaces/{repo_id}"

    print(f"Usuario: {usuario}")
    print(f"Space:   {repo_id}")
    print(f"URL:     {url}")

    if not os.getenv("OPENROUTER_API_KEY"):
        print("AVISO: OPENROUTER_API_KEY no está definida; el Space arrancará sin LLM.")

    if args.dry_run:
        print("\n[dry-run] Se subirían los ficheros del proyecto (sin .venv, .env ni informes).")
        print(f"[dry-run] Secretos configurados: {', '.join(k for k in SECRETOS if os.getenv(k))}")
        print(f"[dry-run] Variables configuradas: {', '.join(k for k in VARIABLES if os.getenv(k))}")
        return

    print("\n1/3 Creando/verificando el Space…")
    api.create_repo(
        repo_id=repo_id,
        repo_type="space",
        space_sdk="gradio",
        private=args.privado,
        exist_ok=True,
    )

    print("2/3 Subiendo el proyecto…")
    api.upload_folder(
        folder_path=str(BASE_DIR),
        repo_id=repo_id,
        repo_type="space",
        ignore_patterns=IGNORAR,
        commit_message="Despliegue del asistente jurídico PORTAM & Asociados",
    )

    print("3/3 Configurando secretos y variables…")
    for clave in SECRETOS:
        valor = os.getenv(clave)
        if valor:
            api.add_space_secret(repo_id=repo_id, key=clave, value=valor)
            print(f"  secreto  {clave}: OK")
    for clave in VARIABLES:
        valor = os.getenv(clave)
        if valor:
            api.add_space_variable(repo_id=repo_id, key=clave, value=valor)
            print(f"  variable {clave}: OK")

    print("\nSpace desplegado. La primera build tarda unos minutos.")
    print(f"Abre: {url}")
    print("Si el Space es privado, recuerda hacerlo público para entregar el enlace.")


if __name__ == "__main__":
    main()
