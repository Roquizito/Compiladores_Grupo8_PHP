---
name: Relato de Bug no Transpilador
about: Reportar falha léxica, sintática, semântica ou divergência de saída entre PHP e C++
title: "[bug] "
labels: bug
---

## Fase Onde Ocorreu o Erro
- [ ] Léxico / Tokenização
- [ ] Sintático / Parsing LALR(1)
- [ ] Semântico / Inferência de Tipos
- [ ] Compilação do C++ gerado (`g++`)
- [ ] Execução (divergência de saída PHP vs C++)

## Código PHP de Reprodução
```php
<?php
// trecho mínimo que reproduz o problema
```

## Comportamento Esperado vs. Obtido
- **Esperado (PHP 8.2+):**
- **Obtido (Transpilador / C++20):**

## Comando Executado
```bash
python3 src/transpilador.py ...
```
