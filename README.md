# Transpilador PHP 8.2+ → C++20 — Compiladores e Paradigmas de Programação (2026.2)

## Identificação do Projeto
* **Instituição:** Universidade do Estado do Rio Grande do Norte (UERN)
* **Componente Curricular:** Compiladores e Paradigmas de Programação
* **Semestre Letivo:** 2026.2
* **Docente:** Prof. Dr. Sebastião E. Alves Filho
* **Repositório:** [https://github.com/Roquizito/Compiladores_Grupo8_PHP](https://github.com/Roquizito/Compiladores_Grupo8_PHP)
* **Linguagem de Origem (*Source*):** PHP (versão 8.2+)
* **Linguagem de Destino (*Target*):** C++20 (`g++ -std=c++20`)

## Integrantes do Grupo 8
* EDUARDO ESTEVAM CARVALHO
* ESTELA VIANA SANTOS
* PAMELA WALLESCA FERNANDES ALVES
* ROQUE CRISOSTOMO GABRIEL NETO
* VINICIUS SAMUEL GOMES MIRANDA

---

## Visão Geral e Documentação Completa

Este projeto implementa um **transpilador completo de PHP 8.2+ para C++20** utilizando abordagem ascendente **LALR(1) livre de conflitos** (via `lark`), acompanhado de construção de **AST tipada**, **Analisador Semântico** (tabela de símbolos, inferência de tipos, resolução de parâmetros nomeados, análise de escape para *closures* e LCA para polimorfismo), **Gerador de Código C++20 idiomático** e uma **biblioteca de runtime *header-only*** (`php_runtime.hpp`) com suporte inclusive a corrotinas nativas C++20 (`<coroutine>`).

* **Relatório Técnico Completo (Justificativa, Tokens, Gramática EBNF e Mapeamento Semântico):** [`docs/DOCUMENTACAO_TRANSPILADOR.md`](docs/DOCUMENTACAO_TRANSPILADOR.md) [`docs/Relatório Técnico - Projeto Final_ Transpilador PHP para C++.md`] (docs/Relatório Técnico - Projeto Final_ Transpilador PHP para C++.md)
* **Registro de Issues e Rastreabilidade de Commits:** [`docs/ISSUES.md`](docs/ISSUES.md)
* **Documentação dos Exemplos Originais em PHP:** [`exemplos_origem/README.md`](exemplos_origem/README.md)

---

## Estrutura do Repositório

```text
Compiladores_Grupo8_PHP/
├── .github/ISSUE_TEMPLATE/       # Templates padronizados de issues (feature/bug)
├── docs/
│   ├── DOCUMENTACAO_TRANSPILADOR.md  # Relatório técnico completo da 3ª avaliação
│   └── ISSUES.md                     # Backlog e rastreabilidade de issues (#1–#7)
├── exemplos_origem/              # 15 programas canônicos em PHP da 1ª unidade
├── src/
│   ├── gramatica.lark            # Especificação léxica + gramática EBNF LALR(1)
│   ├── ast_nodes.py              # Nós tipados da Árvore Sintática Abstrata (AST)
│   ├── parser.py                 # Frontend léxico/sintático (Lark -> AST)
│   ├── semantic.py               # Analisador semântico e tabela de símbolos
│   ├── codegen.py                # Gerador de código C++20
│   ├── runtime/php_runtime.hpp   # Runtime header-only C++20
│   ├── transpilador.py           # CLI principal do transpilador
│   └── teste.php                 # Script interativo de validação (readline/if/while/func)
├── tests/
│   ├── test_lexer.py             # Testes unitários da análise léxica
│   ├── test_parser.py            # Testes unitários da análise sintática e AST
│   ├── test_semantic_codegen.py  # Testes unitários da análise semântica e codegen
│   └── test_e2e_exemplos.py      # Testes E2E: todos os 15 exemplos + teste.php vs PHP 8.3
└── requirements.txt              # Dependência Python (lark)
```

---

## Como Instalar e Executar

### 1. Configurar ambiente Python
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Transpilar, compilar e executar programas PHP em C++20
```bash
# Transpilar e executar qualquer um dos 15 exemplos da 1ª unidade
python3 src/transpilador.py exemplos_origem/01_nomes_identificadores.php build/ex01.cpp --run
python3 src/transpilador.py exemplos_origem/12_corrotinas_geradores.php build/ex12.cpp --run
python3 src/transpilador.py exemplos_origem/13_heranca_polimorfismo.php build/ex13.cpp --run

# Inspecionar tokens (análise léxica) e AST (análise sintática)
python3 src/transpilador.py exemplos_origem/07_subprogramas_perfil.php build/ex07.cpp --tokens --ast

# Transpilar arquivo C++20 autossuficiente (com runtime embutido)
python3 src/transpilador.py src/teste.php build/teste.cpp --embed-runtime --run
```

### 3. Executar a suíte completa de testes automatizados
```bash
python3 -m unittest discover -s tests -v
```
Todos os **49 testes** (léxico, sintático, semântico, codegen e execução E2E comparada ao interpretador PHP 8.3 para os 15 exemplos de `exemplos_origem/`, `src/teste.php` e casos extras de abrangência) passam integralmente.
