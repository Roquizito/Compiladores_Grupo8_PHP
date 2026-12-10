# Registro de Issues e Rastreabilidade do Processo de Construção

Este documento registra as issues planejadas e executadas durante a finalização do **Transpilador PHP 8.2+ → C++20** (3ª Avaliação — Compiladores e Paradigmas de Programação, UERN 2026.2), com rastreabilidade direta para os commits do repositório (`Closes #N`).

## Resumo do Quadro de Issues

| ID | Título | Rótulos | Status |
| :---: | :--- | :--- | :---: |
| **#1** | Configurar ambiente, `.gitignore` e templates/registro de issues | `chore`, `docs` | Concluída |
| **#2** | Expandir especificação léxica e gramática EBNF LALR(1) para PHP 8.2+ | `lexer`, `parser`, `enhancement` | Concluída |
| **#3** | Implementar AST tipada e Analisador Semântico (Tabela de Símbolos, Escopos e Tipos) | `ast`, `semantic`, `enhancement` | Concluída |
| **#4** | Implementar biblioteca de runtime header-only em C++20 (`php_runtime.hpp`) | `runtime`, `c++20`, `enhancement` | Concluída |
| **#5** | Implementar gerador de código C++20 idiomático e CLI completa do transpilador | `codegen`, `cli`, `enhancement` | Concluída |
| **#6** | Implementar suíte de testes automatizados (léxico, sintático, semântico e E2E dos 15 exemplos) | `tests`, `qa` | Concluída |
| **#7** | Elaborar documentação técnica completa (Especificação Léxica, Gramática EBNF e Relatório Final) | `docs`, `deliverable` | Concluída |

---

## Detalhamento das Issues

### Issue #1 — Configurar ambiente, `.gitignore` e gestão de issues
- **Objetivo:** Padronizar higiene do repositório (`.gitignore` para `.venv/`, `__pycache__/`, binários C++ e arquivos gerados), criar templates de issues em `.github/ISSUE_TEMPLATE/` e estabelecer o backlog rastreável em `docs/ISSUES.md`.
- **Critérios de Aceitação:**
  - `.gitignore` cobrindo artefatos Python e C++.
  - Templates de issue de funcionalidade e bug em `.github/ISSUE_TEMPLATE/`.
  - Backlog completo documentado em `docs/ISSUES.md`.

### Issue #2 — Expandir especificação léxica e gramática EBNF LALR(1) para PHP 8.2+
- **Objetivo:** Evoluir `src/gramatica.lark` de um protótipo mínimo para uma gramática LALR(1) determinística capaz de reconhecer todos os comandos obrigatórios da avaliação e todos os 15 programas canônicos de `exemplos_origem/`.
- **Escopo:**
  - Tags PHP (`<?php` e `?>` opcional), comentários (`//`, `#`, `/* ... */`, `/** ... */`), diretivas `declare(strict_types=1)`.
  - Literais (`int`, `float`, `bool`, `null`, strings simples e duplas com escape e interpolação `{$expr}`), arrays literais (`[...]`).
  - Operadores aritméticos (`+`, `-`, `*`, `/`, `%`), atribuição composta (`+=`, `-=`, `*=`, `/=`, `%=`, `.=`), unários (`!`, `-`, `+`, `++`, `--`), concatenação (`.`), relacionais/identidade (`==`, `===`, `!=`, `!==`, `<`, `<=`, `>`, `>=`), lógicos (`&&`, `and`, `||`, `or`), ternário (`?:`), match (`=>`).
  - Controle de fluxo: `if/elseif/else`, `switch/case/default`, `match`, `while`, `do-while`, `for`, `foreach ($arr as $v)` e `foreach ($arr as $k => $v)`, `break`, `continue`.
  - Subprogramas: tipagem de parâmetros e retorno, valores default, passagem por referência (`&`), argumentos nomeados (`nome: expr`), `static`, `global`, `const`, `define()`, first-class callables (`func(...)`), arrow functions (`fn(...) => expr`), closures (`function(...) use (...)`), corrotinas (`yield`, `yield $k => $v`).
  - POO e Exceções: `abstract class`, `class ... extends ...`, visibilidade (`public`, `protected`, `private`), constructor property promotion, `new`, acesso a membros/métodos (`->`), `try / catch / finally`, `throw`, `assert`.
- **Critérios de Aceitação:**
  - Gramática compila no Lark com `parser="lalr"` sem conflitos ambíguos.
  - Parsing bem-sucedido de `src/teste.php` e de todos os 15 arquivos em `exemplos_origem/`.

### Issue #3 — Implementar AST tipada e Analisador Semântico
- **Objetivo:** Separar claramente a construção da Árvore Sintática Abstrata (`src/ast_nodes.py`, `src/parser.py`) da Análise Semântica (`src/semantic.py`), evitando geração acoplada diretamente à árvore concreta.
- **Escopo:**
  - Dataclasses Python para todos os nós de declarações, comandos e expressões.
  - Tabela de símbolos hierárquica por escopo (global, funções, métodos, classes, closures).
  - Resolução *case-insensitive* de nomes de funções (preservando sensibilidade a caixa em variáveis `$var` vs `$VAR`).
  - Detecção de variáveis dinamicamente retipadas (`PhpVar` — Ex. 02).
  - Rastreamento de variáveis globais acessadas via `global` (Ex. 05) e estáticas via `static` (Ex. 03).
  - Resolução estática de argumentos nomeados e preenchimento de valores default (Ex. 07).
  - Análise de escape para closures com captura por referência (`use (&$var)` → alocação em heap com `std::shared_ptr`, Ex. 11).
  - Inferência de Ancestral Comum Mínimo (LCA) em arrays polimórficos de objetos (Ex. 13).
  - Identificação automática de funções geradoras (`yield` → `Generator<K, V>`, Ex. 12).
- **Critérios de Aceitação:**
  - AST e tabela de símbolos construídas sem erros para todos os exemplos.

### Issue #4 — Implementar biblioteca de runtime header-only em C++20 (`php_runtime.hpp`)
- **Objetivo:** Fornecer suporte de tempo de execução leve, portável e sem dependências externas em `src/runtime/php_runtime.hpp` para recursos nativos do PHP no alvo C++20.
- **Escopo:**
  - `php_rt::PhpVar` baseado em `std::variant` com operadores e coerção/formatação compatível com PHP.
  - `php_rt::Generator<K, V>` implementado com corrotinas nativas C++20 (`<coroutine>`, `co_yield`), oferecendo `valid()`, `key()`, `current()` e `next()`.
  - `php_rt::Exception` (com `getMessage()`), `php_rt::AssertionError` e guarda RAII `php_rt::Finally`.
  - Funções da biblioteca padrão PHP utilizadas: `gettype`, `microtime`, `is_numeric`, `in_array`, `preg_match`, `bin2hex`, `base64_encode`, `array_map`, `implode`, `strtoupper`, `strlen`, `php_assert`, `var_dump`, `readline`, `to_string`.
- **Critérios de Aceitação:**
  - Compilação limpa com `g++ -std=c++20 -Wall -Wextra` sem warnings críticos.

### Issue #5 — Implementar gerador de código C++20 idiomático e CLI completa
- **Objetivo:** Implementar `src/codegen.py` e atualizar `src/transpilador.py` para emitir código C++20 legível, bem indentado e executável, com opções de inspeção léxica/sintática e compilação integrada.
- **Escopo:**
  - Emissão organizada: includes, declarações forward, classes, constantes/globais, funções/templates/corrotinas e `int main()`.
  - Flags CLI: `--tokens` (inspeção léxica), `--ast` (inspeção sintática), `--compile` (invoca `g++ -std=c++20`), `--run` (compila e executa), `--embed-runtime` (opcional para arquivo C++ autossuficiente).
  - Compatibilidade total com a chamada `python3 src/transpilador.py <entrada.php> <saida.cpp>`.
- **Critérios de Aceitação:**
  - Todos os 15 exemplos em `exemplos_origem/` e `src/teste.php` transpilam, compilam e executam corretamente.

### Issue #6 — Implementar suíte de testes automatizados (unitários + E2E)
- **Objetivo:** Garantir regressão zero e comprovar formalmente a corretude da transpilação comparando a saída do binário C++ compilado contra o interpretador oficial PHP 8.3.
- **Escopo:**
  - `tests/test_lexer.py`: validação de tokens, prioridades, strings interpoladas, comentários e erros léxicos.
  - `tests/test_parser.py`: validação da árvore sintática para todas as estruturas de controle, precedência de operadores e rejeição de sintaxe inválida.
  - `tests/test_semantic_codegen.py`: validação de escopos, tipagem dinâmica, named arguments, escape de closures e código C++ gerado.
  - `tests/test_e2e_exemplos.py`: compilação e execução real em C++20 comparada byte a byte (com tolerância controlada apenas para timestamp dinâmico de `microtime(true)` no Ex. 04) contra `php -d zend.assertions=1 -d assert.exception=1` para os 15 exemplos, além de `src/teste.php` (com entrada simulada via `stdin`) e testes extras de `for`, `do-while`, `switch/case` e operadores lógicos.
- **Critérios de Aceitação:**
  - 100% dos testes passando via `python3 -m unittest discover -s tests -v`.

### Issue #7 — Elaborar documentação técnica completa
- **Objetivo:** Atender com rigor a todos os critérios de documentação exigidos pelo documento *Projeto Final do Transpilador - 3ª avaliação.pdf*.
- **Escopo:**
  - `docs/DOCUMENTACAO_TRANSPILADOR.md`: documento técnico completo contendo linguagem de origem e destino, justificativa técnica/acadêmica, especificação completa dos tokens (literais, símbolos, palavras reservadas e prioridades), gramática EBNF formal completa, arquitetura do pipeline com diagramas Mermaid, mapeamento semântico PHP → C++20, instruções de instalação/execução e relatório de validação dos 15 exemplos.
  - `README.md`: visão geral atualizada do projeto, link do repositório, quickstart, arquitetura, tabela de cobertura e comandos de teste.
- **Critérios de Aceitação:**
  - Todos os itens obrigatórios do enunciado da 3ª avaliação presentes e revisados.
