"""Verificación de la semana 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))


def check_imports():
    pkgs = ["yaml", "pydantic", "dotenv", "sqlalchemy", "openai", "fitz"]
    ok = True
    for p in pkgs:
        try:
            __import__(p)
            print(f"  ✓ {p}")
        except ImportError:
            print(f"  ✗ {p}")
            ok = False
    return ok


def check_config_loader():
    from core.config_loader import ConfigLoader
    loader = ConfigLoader(Path("clients"))

    # Listar clientes disponibles
    clients = loader.list_clients()
    print(f"  ✓ Clientes disponibles: {clients}")

    # Cargar config demo
    config = loader.load("demo")
    print(f"  ✓ Cliente cargado: {config.client.name}")
    print(f"  ✓ Tipo documento:  {config.client.document_type}")
    print(f"  ✓ Campos a extraer ({len(config.field_names)}):")
    for f in config.extraction.fields:
        req = "requerido" if f.required else "opcional"
        print(f"      - {f.name} ({f.type}, {req})")
    print(f"  ✓ Reglas de validación: {len(config.validation_rules)}")
    return True


def check_settings():
    from settings import OPENAI_API_KEY, DB_URL, CLIENTS_DIR
    if not OPENAI_API_KEY:
        print("  ✗ OPENAI_API_KEY vacío en .env")
        return False
    print(f"  ✓ OPENAI_API_KEY configurado")
    print(f"  ✓ DB_URL: {DB_URL.replace(DB_URL.split('@')[0].split(':')[-1], '***')}")
    print(f"  ✓ CLIENTS_DIR: {CLIENTS_DIR}")
    return True


def check_database():
    from settings import DB_URL
    from sqlalchemy import create_engine, text
    try:
        engine = create_engine(DB_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print(f"  ✓ PostgreSQL conectado (base: docflow)")
        return True
    except Exception as e:
        print(f"  ✗ PostgreSQL: {e}")
        return False


if __name__ == "__main__":
    print("\n" + "="*55)
    print("  DOCFLOW — Verificación Semana 1")
    print("="*55)

    results = {}

    print("\n[1] Dependencias:")
    results["imports"] = check_imports()

    print("\n[2] Variables de entorno:")
    results["settings"] = check_settings()

    print("\n[3] Config Loader:")
    results["config"] = check_config_loader()

    print("\n[4] PostgreSQL:")
    results["database"] = check_database()

    print("\n" + "="*55)
    passed = sum(results.values())
    total  = len(results)
    if passed == total:
        print(f"  ✓ SEMANA 1 COMPLETA ({passed}/{total})")
        print("  Próximo paso: Semana 2 → PDFReader")
    else:
        failed = [k for k, v in results.items() if not v]
        print(f"  ✗ Revisar: {failed}")
    print("="*55 + "\n")