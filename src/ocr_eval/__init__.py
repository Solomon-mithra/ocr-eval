"""OCR Eval compares plain-text document transcriptions."""


def main() -> None:
    from .cli import main as run_cli

    run_cli()
