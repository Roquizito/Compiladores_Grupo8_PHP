---
name: Funcionalidade / Evolução do Transpilador
about: Propor uma nova regra gramatical, fase de análise ou recurso de geração de código C++
title: "[feat] "
labels: enhancement
---

## Fase do Transpilador Impactada
- [ ] Análise Léxica (`src/gramatica.lark`)
- [ ] Análise Sintática / AST (`src/gramatica.lark`, `src/ast_nodes.py`, `src/parser.py`)
- [ ] Análise Semântica (`src/semantic.py`)
- [ ] Geração de Código C++ (`src/codegen.py`)
- [ ] Runtime C++20 (`src/runtime/php_runtime.hpp`)
- [ ] Testes / Documentação

## Descrição Técnica
Descreva o constructo PHP (origem) e o mapeamento semântico esperado em C++20 (destino).

## Exemplo de Entrada (PHP) e Saída Esperada (C++)
```php
<?php
// exemplo PHP
```

## Critérios de Aceitação
- [ ] Tokens e produções EBNF documentados
- [ ] Transpilação sem erros e compilação limpa com `g++ -std=c++20`
- [ ] Testes unitários e/ou E2E adicionados e aprovados
