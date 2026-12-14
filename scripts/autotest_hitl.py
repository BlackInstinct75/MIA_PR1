"""Autotest determinista del flujo Human-in-the-Loop (no consume API).

Comprueba que:
1. Al preparar el borrador, el agente se interrumpe y NO escribe ningún fichero.
2. Al aprobar, se reanuda la ejecución y se guarda el informe.
3. Al rechazar, no se guarda nada.

Usa un modelo falso que emite una llamada a `guardar_informe_preliminar` y una respuesta
final, por lo que no necesita OPENROUTER_API_KEY.

Uso:
    python -m scripts.autotest_hitl
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

import src.agent as A  # noqa: E402

fallos = 0


def check(nombre: str, condicion: bool, detalle: str = "") -> None:
    global fallos
    if condicion:
        print(f"[OK]    {nombre}")
    else:
        fallos += 1
        print(f"[FALLO] {nombre} {detalle}")


class ModeloFalsoConHerramientas(GenericFakeChatModel):
    """Modelo falso que soporta `bind_tools` (lo exige el agente de LangChain)."""

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001, ANN003
        return self


def _modelo_para(contenido: str) -> ModeloFalsoConHerramientas:
    """Primera respuesta: llamada al guardado. Segunda: confirmación final."""
    return ModeloFalsoConHerramientas(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "guardar_informe_preliminar",
                            "args": {
                                "titulo_corto": "despido_demo",
                                "contenido_markdown": contenido,
                            },
                            "id": "call_guardar",
                        }
                    ],
                ),
                AIMessage(content="Borrador preparado para revisión."),
            ]
        )
    )


def _preparar_entorno(modelo) -> None:  # noqa: ANN001
    A._PENDIENTES.clear()
    A._AGENTE_SINGLETON = None
    A._get_llm = lambda temperature=0.1: modelo  # type: ignore[assignment]
    A._clasificar_consulta = lambda *args, **kwargs: A.DecisionTriaje(  # type: ignore[assignment]
        en_ambito=True,
        urgencia="alta",
        motivo="Despido con plazo de caducidad en curso.",
    )


def main() -> None:
    informe = (
        "# Informe preliminar — despido demo\n\n"
        "## 1. Resumen de hechos\nTrabajador A, despido disciplinario sin expediente.\n\n"
        "## 7. Control humano\n- [ ] Validado por letrado responsable.\n"
    )

    with tempfile.TemporaryDirectory() as tmp:
        A.INFORMES_DIR = Path(tmp)

        # --- Aprobación -----------------------------------------------------
        _preparar_entorno(_modelo_para(informe))
        inicio = A.iniciar_triaje("Despido disciplinario sin carta previa.", "Derecho Laboral")
        check("El borrador queda pendiente de aprobación", inicio["pendiente"] is True)
        check("No se escribe ningún fichero antes de aprobar", not list(Path(tmp).glob("*.md")))
        check("El borrador contiene el informe", "Resumen de hechos" in inicio["borrador"])
        check("La alerta avisa de HITL", "HITL" in inicio["alerta"])

        fin = A.decidir_triaje(inicio["sesion"], aprobar=True)
        check("La aprobación guarda el informe", bool(fin["ruta_informe"]))
        check(
            "El fichero aprobado existe en disco",
            bool(fin["ruta_informe"]) and Path(fin["ruta_informe"]).exists(),
        )
        check("La sesión pendiente se limpia tras aprobar", inicio["sesion"] not in A._PENDIENTES)

        # --- Rechazo --------------------------------------------------------
        _preparar_entorno(_modelo_para(informe))
        inicio2 = A.iniciar_triaje("Despido disciplinario sin carta previa.", "Derecho Laboral")
        check("Segundo borrador pendiente", inicio2["pendiente"] is True)
        antes = set(Path(tmp).glob("*.md"))
        fin2 = A.decidir_triaje(inicio2["sesion"], aprobar=False, motivo="Falta el art. 55 ET")
        check("El rechazo no guarda fichero", not fin2["ruta_informe"])
        check("El rechazo no crea ficheros nuevos", set(Path(tmp).glob("*.md")) == antes)
        check("La alerta refleja el rechazo", "Rechazado" in fin2["alerta"])
        check("El motivo del rechazo se conserva", "art. 55" in fin2["resumen"])

    print("-" * 60)
    if fallos:
        print(f"{fallos} fallo(s).")
        sys.exit(1)
    print("Flujo HITL verificado: pendiente → aprobar/rechazar.")


if __name__ == "__main__":
    main()
