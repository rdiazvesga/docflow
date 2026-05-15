"""
Script de demostración completo de DocFlow.

Procesa los PDFs de prueba del cliente demo y muestra resultados.

Uso:
    python scripts/run_demo.py
    python scripts/run_demo.py --client demo
"""
import sys
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def parse_args():
    p = argparse.ArgumentParser(description="Demo DocFlow")
    p.add_argument("--client",  default="demo")
    p.add_argument("--verbose", action="store_true")
    return p.parse_args()


def main():
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    from dotenv import load_dotenv
    load_dotenv()

    from settings import OPENAI_API_KEY, OPENAI_MODEL, DB_URL, CLIENTS_DIR
    from pipeline import DocFlowPipeline

    print("\n" + "="*60)
    print("  DOCFLOW — Demo completo")
    print("="*60)
    print(f"  Cliente:    {args.client}")
    print(f"  Modelo LLM: {OPENAI_MODEL}")
    print(f"  PDFs:       clients/{args.client}/sample_docs/")
    print("="*60 + "\n")

    pipeline = DocFlowPipeline(
        clients_dir=CLIENTS_DIR,
        openai_api_key=OPENAI_API_KEY,
        db_url=DB_URL,
        openai_model=OPENAI_MODEL,
        output_dir=Path("outputs"),
    )

    sample_dir = CLIENTS_DIR / args.client / "sample_docs"
    results    = pipeline.process_directory(sample_dir, args.client)

    print("\n" + "="*60)
    print("  RESULTADOS")
    print("="*60)

    total_cost = 0
    for r in results:
        icon = "✓" if r.success else "✗"
        print(f"\n  {icon} {r.file_name}")
        if r.success:
            print(f"    Validación : {r.validation_status}")
            print(f"    Tokens     : {r.tokens_used}")
            print(f"    Costo      : ${r.cost_usd:.5f} USD")
            print(f"    Tiempo     : {r.duration_ms:.0f}ms")
            print(f"    Campos extraídos:")
            for k, v in r.extracted_fields.items():
                if v is not None:
                    print(f"      {k}: {v}")
            total_cost += r.cost_usd
        else:
            print(f"    Error: {r.error}")

    # Resumen
    success_count = sum(1 for r in results if r.success)
    print(f"\n{'='*60}")
    print(f"  Procesados   : {success_count}/{len(results)}")
    print(f"  Costo total  : ${total_cost:.5f} USD")

    # Resumen DB
    summary = pipeline.db.get_summary(args.client)
    print(f"\n  Historial en DB (cliente {args.client}):")
    for k, v in summary.items():
        print(f"    {k}: {v}")

    print(f"\n{'='*60}")
    print("  Demo completado.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()