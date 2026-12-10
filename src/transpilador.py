#!/usr/bin/env python3
"""CLI principal do Transpilador PHP 8.2+ -> C++20 (Grupo 8 — UERN 2026.2).

Uso:
    python3 src/transpilador.py <arquivo_entrada.php> [arquivo_saida.cpp] [opções]

Opções:
    --tokens         Exibe os tokens gerados pela análise léxica
    --ast            Exibe a Árvore Sintática Abstrata (AST) construída
    --compile        Compila o arquivo C++20 gerado usando g++
    --run            Compila e executa o binário nativo gerado
    --embed-runtime  Embute php_runtime.hpp no arquivo C++ gerado (autossuficiente)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Optional

# Permite executar tanto como `python3 src/transpilador.py` quanto como `python3 -m src.transpilador`
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.codegen import RUNTIME_HEADER_PATH, generate_cpp
from src.parser import format_ast, lex_php, parse_php
from src.semantic import analyze_program


def transpilar_codigo(codigo_php: str, embed_runtime: bool = False) -> str:
    """Executa o pipeline completo (Léxico -> Sintático/AST -> Semântico -> C++20)."""
    ast = parse_php(codigo_php)
    sem = analyze_program(ast)
    return generate_cpp(ast, sem, embed_runtime=embed_runtime)


def transpilar(
    arquivo_php: str | Path,
    arquivo_cpp: str | Path,
    *,
    embed_runtime: bool = False,
    show_tokens: bool = False,
    show_ast: bool = False,
) -> Path:
    """Lê arquivo PHP, executa a transpilação completa e grava o arquivo C++20."""
    src_path = Path(arquivo_php)
    dst_path = Path(arquivo_cpp)

    codigo_php = src_path.read_text(encoding="utf-8")

    if show_tokens:
        tokens = lex_php(codigo_php)
        print("=== ANÁLISE LÉXICA (TOKENS) ===")
        for tok in tokens:
            print(f"  L{tok.line}:C{tok.column:<4} {tok.type:<16} {tok.value!r}")
        print()

    ast = parse_php(codigo_php)
    if show_ast:
        print("=== ANÁLISE SINTÁTICA (AST) ===")
        print(format_ast(ast))
        print()

    sem = analyze_program(ast)
    codigo_cpp = generate_cpp(ast, sem, embed_runtime=embed_runtime)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text(codigo_cpp, encoding="utf-8")
    return dst_path


def compilar_cpp(
    arquivo_cpp: str | Path,
    binario_saida: Optional[str | Path] = None,
    compiler: str = "g++",
) -> Path:
    """Compila o código C++20 gerado utilizando g++ com inclusão automática do runtime."""
    cpp_path = Path(arquivo_cpp)
    bin_path = Path(binario_saida) if binario_saida else cpp_path.with_suffix(".out")
    runtime_dir = RUNTIME_HEADER_PATH.parent

    cmd = [
        compiler,
        "-std=c++20",
        "-O2",
        "-I",
        str(runtime_dir),
        str(cpp_path),
        "-o",
        str(bin_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Falha na compilação C++ ({compiler}):\n{res.stderr}"
        )
    return bin_path


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Transpilador PHP 8.2+ para C++20 — Compiladores UERN 2026.2 (Grupo 8)"
    )
    parser.add_argument(
        "entrada",
        nargs="?",
        default=str(Path(__file__).resolve().parent / "teste.php"),
        help="Caminho do arquivo fonte PHP (.php)",
    )
    parser.add_argument(
        "saida",
        nargs="?",
        default=None,
        help="Caminho do arquivo destino C++ (.cpp)",
    )
    parser.add_argument(
        "--tokens",
        action="store_true",
        help="Exibe os tokens produzidos pela análise léxica",
    )
    parser.add_argument(
        "--ast",
        action="store_true",
        help="Exibe a Árvore Sintática Abstrata (AST)",
    )
    parser.add_argument(
        "--compile",
        action="store_true",
        help="Compila o arquivo C++20 gerado com g++",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Compila e executa o binário nativo gerado",
    )
    parser.add_argument(
        "--embed-runtime",
        action="store_true",
        help="Embute php_runtime.hpp no .cpp gerado (sem necessidade de -I)",
    )

    args = parser.parse_args(argv)
    entrada = Path(args.entrada)
    saida = Path(args.saida) if args.saida else entrada.with_suffix(".cpp")

    dst = transpilar(
        entrada,
        saida,
        embed_runtime=args.embed_runtime,
        show_tokens=args.tokens,
        show_ast=args.ast,
    )
    print(f"Sucesso! Arquivo '{dst}' gerado.")

    if args.compile or args.run:
        bin_path = compilar_cpp(dst)
        print(f"Compilado com sucesso: '{bin_path}'")
        if args.run:
            exec_res = subprocess.run([str(bin_path)])
            return exec_res.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
