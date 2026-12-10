# Documentação Técnica — Transpilador PHP 8.2+ → C++20

## 1. Identificação do Trabalho

* **Instituição:** Universidade do Estado do Rio Grande do Norte (UERN)
* **Componente Curricular:** Compiladores e Paradigmas de Programação (2026.2)
* **Avaliação:** 3ª Avaliação — Projeto Final do Transpilador
* **Docente:** Prof. Dr. Sebastião E. Alves Filho
* **Repositório Oficial:** [https://github.com/Roquizito/Compiladores_Grupo8_PHP](https://github.com/Roquizito/Compiladores_Grupo8_PHP)
* **Integrantes do Grupo 8:**
  * Eduardo Estevam Carvalho
  * Estela Viana Santos
  * Pamela Wallesca Fernandes Alves
  * Roque Crisostomo Gabriel Neto
  * Vinicius Samuel Gomes Miranda

---

## 2. Linguagens e Justificativa

### 2.1 Linguagem de Origem e Linguagem de Destino
* **Linguagem de Origem (*Source*):** **PHP 8.2+** — linguagem multiparadigma (imperativa, funcional e orientada a objetos), de tipagem dinâmica com suporte opcional a verificação estrita (`declare(strict_types=1)`), tradicionalmente executada por máquina virtual interpretada (*Zend Engine*).
* **Linguagem de Destino (*Target*):** **C++20** — linguagem compilada *Ahead-of-Time* (AOT) para código de máquina nativo, estaticamente tipada, com suporte a abstrações de custo zero, programação genérica (*templates*), gestão determinística de memória (RAII / *smart pointers*), tipos soma (`std::variant`) e corrotinas nativas (`<coroutine>`).

### 2.2 Justificativa
A transpilação de **PHP para C++20** é técnica e academicamente relevante por quatro razões centrais:

1. **Eliminação do *overhead* de máquina virtual e ganho de desempenho nativo:** Programas PHP padrão dependem do ciclo de compilação em *opcodes* e despacho na *Zend VM* a cada execução. Ao traduzir o código-fonte PHP para C++20 e compilá-lo com otimizações nativas (`g++ -std=c++20 -O2`), obtêm-se binários nativos autônomos com eliminação do custo interpretativo e aplicação de otimizações avançadas do backend GCC/Clang (*inlining*, propagação de constantes e eliminação de código morto).
2. **Precedente consolidado na indústria (*HipHop for PHP — HPHPc*):** A viabilidade prática desta abordagem foi demonstrada em escala industrial pela Meta (Facebook) com o projeto **HPHPc**, que transpilava código PHP de produção para C++ otimizado, reduzindo drasticamente o consumo de CPU em servidores de alta demanda.
3. **Antecipação de garantias estáticas (*Static Analysis*):** Durante a transpilação, o analisador semântico realiza inferência de tipos, resolução estática de chamadas *case-insensitive*, reordenação de argumentos nomeados (*named arguments*) com preenchimento de valores *default* em tempo de compilação e análise de escape para *closures* que capturam variáveis por referência.
4. **Cobertura integral dos paradigmas da disciplina:** Traduzir não apenas comandos imperativos básicos, mas também os 15 programas canônicos da 1ª unidade (tipagem dinâmica, variáveis estáticas/globais, `match`, parâmetros nomeados e por referência, *first-class callables*, *arrow functions*, *closures*, corrotinas `yield`, herança/polimorfismo, exceções `try/catch/finally` e asserções) demonstra de ponta a ponta o funcionamento integrado de todas as fases clássicas de um compilador.

---

## 3. Arquitetura do Transpilador

O transpilador adota uma **abordagem ascendente LALR(1)** utilizando a biblioteca **Lark** (equivalente moderno em Python ao fluxo Flex/Bison), estruturada em um pipeline modular de cinco etapas:

```mermaid
flowchart LR
    A["Código-Fonte PHP 8.2+ (.php)"] --> B["Análise Léxica e Sintática LALR(1) (gramatica.lark + parser.py)"]
    B --> C["AST Tipada (ast_nodes.py)"]
    C --> D["Análise Semântica e Tabela de Símbolos (semantic.py)"]
    D --> E["Geração de Código C++20 (codegen.py)"]
    E --> F["Código C++20 + php_runtime.hpp"]
    F --> G["Compilador Nativo (g++ -std=c++20 -O2)"]
    G --> H["Executável Nativo"]
```

### Organização Modular em `src/`
| Arquivo | Responsabilidade |
| :--- | :--- |
| `src/gramatica.lark` | Especificação formal dos tokens (com prioridades léxicas) e da gramática EBNF **LALR(1) livre de conflitos**. |
| `src/ast_nodes.py` | Definição dos nós tipados da Árvore Sintática Abstrata (AST) via `dataclasses`. |
| `src/parser.py` | Frontend léxico/sintático: tokenização completa (`--tokens`), parsing LALR(1), decodificação de strings com escapes/interpolação `{$expr}` e construção/impressão da AST (`--ast`). |
| `src/semantic.py` | Tabela de símbolos por escopo, resolução *case-insensitive* de subprogramas, detecção de retipagem dinâmica (`PhpVar`), *hoisting* de globais, análise de escape para *closures*, reordenação de *named arguments* e cálculo de Ancestral Comum Mínimo (LCA) em hierarquias de classes. |
| `src/codegen.py` | Síntese de código C++20 estruturado, indentado e idiomático. |
| `src/runtime/php_runtime.hpp` | Biblioteca *header-only* em C++20 fornecendo `PhpVar`, `AssocArray<K, V>`, `Generator<K, V>` (`<coroutine>`), `Exception`, `AssertionError`, guarda RAII `Finally`, divisão `div` e funções padrão do PHP. |
| `src/transpilador.py` | Interface CLI unificada com suporte a inspeção (`--tokens`, `--ast`), geração autossuficiente (`--embed-runtime`), compilação (`--compile`) e execução (`--run`). |

---

## 4. Análise Léxica — Especificação de Tokens

O analisador léxico opera de forma contextual integrada ao autômato LALR(1), empregando prioridades explícitas (`.3 > .2 > .1`) e correspondência pelo maior prefixo (*maximal munch*) para evitar ambiguidades entre operadores multi-caractere, palavras reservadas e identificadores.

### 4.1 Delimitadores e Comentários
| Token | Expressão Regular / Padrão | Prioridade | Descrição |
| :--- | :--- | :---: | :--- |
| `PHP_OPEN` | `"<?php"` | Padrão | Tag obrigatória de abertura de código PHP. |
| `PHP_CLOSE` | `"?>"` | Padrão | Tag opcional de fechamento (omitida em módulos PSR-12). |
| `COMMENT` | `/\/\/[^\n]*/ \| /#[^\n]*/ \| /\/\*[\s\S]*?\*\//` | Ignorado | Comentários de linha (`//`, `#`), bloco (`/* ... */`) e docblocks (`/** ... */`). |
| `WS` | `common.WS` (`[ \t\r\n]+`) | Ignorado | Espaços em branco e quebras de linha. |

### 4.2 Literais dos Tipos de Dados
| Token | Expressão Regular | Prioridade | Exemplo PHP | Observações |
| :--- | :--- | :---: | :--- | :--- |
| `FLOAT` | `/\d+\.\d+/` | `.2` | `0.15`, `100.0` | Prioridade maior que `INT` para evitar quebra no ponto decimal. |
| `INT` | `/\d+/` | `.1` | `42`, `1024` | Literais inteiros decimais. |
| `BOOL` | `/\b(?:true\|false)\b/` | `.2` | `true`, `false` | Delimitado por fronteira de palavra (`\b`) para não colidir com identificadores como `trueValue`. |
| `NULL` | `/\bnull\b/` | `.2` | `null` | Literal nulo com fronteira de palavra. |
| `DQ_STRING` | `/"(?:\\.\|[^"\\])*"/` | `.1` | `"Valor: {$x}\n"` | Suporta escapes (`\n`, `\t`, `\"`, `\$`, `\\`) e interpolação de expressões `{$expr}` e `$var`. |
| `SQ_STRING` | `/'(?:\\.\|[^'\\])*'/` | `.1` | `'/^[a-zA-Z_]\w*$/'` | String literal sem interpolação; apenas `\'` e `\\` são escapados. |

### 4.3 Identificadores e Chaves Especiais
| Token | Expressão Regular | Prioridade | Sensibilidade | Descrição |
| :--- | :--- | :---: | :---: | :--- |
| `VAR` | `/\$[a-zA-Z_][a-zA-Z0-9_]*/` | `.1` | *Case-sensitive* | Variáveis prefixadas pelo sigil obrigatório `$` (`$taxa` ≠ `$TAXA`). |
| `ID` | `/[a-zA-Z_][a-zA-Z0-9_]*/` | `.1` | Funções/classes *case-insensitive* | Nomes de funções, classes, constantes, métodos, propriedades e anotações de tipo. |
| `NAMED_ARG_KEY` | `/[a-zA-Z_][a-zA-Z0-9_]*:(?!:)/` | `.3` | *Case-sensitive* | Chave de parâmetro nomeado em chamadas (ex.: `emitirAvisos:`), garantindo determinação LALR(1) sem conflito com operador ternário (`?:`). |

### 4.4 Palavras Reservadas Suportadas
* **Declarações e Escopo:** `declare`, `const`, `static`, `global`, `function`, `fn`, `use`, `abstract`, `class`, `extends`, `public`, `protected`, `private`, `new`
* **Entrada/Saída e Fluxo de Controle:** `echo`, `if`, `elseif`, `else`, `switch`, `case`, `default`, `match`, `while`, `do`, `for`, `foreach`, `as`, `break`, `continue`, `return`, `yield`
* **Exceções e Operadores Textuais:** `try`, `catch`, `finally`, `throw`, `and`, `or`, `true`, `false`, `null`
* **Anotações de Tipo Reconhecidas:** `int`, `float`, `string`, `bool`, `void`, `array`, `callable`, `Closure`, `Generator` e nomes de classes definidas pelo usuário.

### 4.5 Operadores e Símbolos de Pontuação
| Token | Lexemas | Prioridade | Categoria |
| :--- | :--- | :---: | :--- |
| `ELLIPSIS` | `...` | `.3` | Sintaxe *first-class callable* (`codificarHex(...)`) |
| `DOUBLE_ARROW` | `=>` | `.3` | Mapeamento chave/valor (`foreach`, `yield`, arrays), `match` e `fn` |
| `ARROW` | `->` | `.3` | Acesso a propriedade e invocação de método de objeto |
| `INC_DEC` | `++`, `--` | `.3` | Pré/pós incremento e decremento |
| `OP_EQ` | `===`, `!==`, `==`, `!=` | `.3` | Igualdade/identidade estrita e abstrata |
| `OP_REL` | `<=`, `>=`, `<`, `>` | `.2` | Comparação relacional |
| `OP_OR` / `KW_OR` | `\|\|`, `or` | `.2` | Disjunção lógica (OU) |
| `OP_AND` / `KW_AND` | `&&`, `and` | `.2` | Conjunção lógica (E) |
| `ASSIGN_OP` | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, `.=` | `.2` | Atribuição simples e composta |
| `OP_CONCAT` | `.` | `.1` | Concatenação de strings |
| `OP_ADD` | `+`, `-` | `.1` | Soma, subtração e sinal unário |
| `OP_MUL` | `*`, `/`, `%` | `.1` | Multiplicação, divisão e módulo |
| `OP_UNARY` | `!` | `.1` | Negação lógica (NÃO) |
| `AMP` | `&` | `.1` | Passagem e captura explícita por referência |
| Pontuação | `(`, `)`, `{`, `}`, `[`, `]`, `,`, `;`, `:`, `?` | Padrão | Delimitadores sintáticos e operador ternário |

---

## 5. Análise Sintática — Gramática EBNF LALR(1)

A gramática implementada em `src/gramatica.lark` foi verificada sob modo estrito de análise LALR(1) do Lark, apresentando **zero conflitos *shift/reduce* e zero conflitos *reduce/reduce***.

### 5.1 Hierarquia de Precedência e Associatividade de Expressões
Da **menor** para a **maior** precedência (em conformidade com PHP 8.2+):

| Nível | Produção | Operadores | Associatividade |
| :---: | :--- | :--- | :--- |
| 1 | `expr_low_or` | `or` | Esquerda |
| 2 | `expr_low_and` | `and` | Esquerda |
| 3 | `expr_assign` | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, `.=`, `fn(...) => ...` | Direita |
| 4 | `expr_ternary` | `? :` | Direita |
| 5 | `expr_or` | `\|\|` | Esquerda |
| 6 | `expr_and` | `&&` | Esquerda |
| 7 | `expr_eq` | `==`, `!=`, `===`, `!==` | Esquerda |
| 8 | `expr_rel` | `<`, `<=`, `>`, `>=` | Esquerda |
| 9 | `expr_concat` | `.` | Esquerda |
| 10 | `expr_add` | `+`, `-` | Esquerda |
| 11 | `expr_mul` | `*`, `/`, `%` | Esquerda |
| 12 | `expr_unary` | `!`, `+`, `-`, `++x`, `--x` | Direita |
| 13 | `expr_postfix` | `f(...)`, `obj->m`, `arr[i]`, `x++`, `x--` | Esquerda |
| 14 | `atomo` | Literais, `VAR`, `ID`, `[...]`, `match`, `function(...)`, `new`, `(expr)` | — |

### 5.2 Produções Gramaticais Completas (EBNF)
```ebnf
start           ::= PHP_OPEN comando* PHP_CLOSE?

comando         ::= declare_cmd | const_decl | static_decl | global_decl
                  | func_decl | class_decl | echo_cmd | if_cmd | switch_cmd
                  | while_cmd | do_while_cmd | for_cmd | foreach_cmd
                  | try_cmd | throw_cmd | return_cmd | yield_cmd
                  | break_cmd | continue_cmd | expr_stmt | empty_stmt

declare_cmd     ::= "declare" "(" ID "=" expr ")" ";"
const_decl      ::= "const" ID "=" expr ";"
static_decl     ::= "static" VAR ("=" expr)? ";"
global_decl     ::= "global" VAR ("," VAR)* ";"
echo_cmd        ::= "echo" expr ("," expr)* ";"

if_cmd          ::= "if" "(" expr ")" bloco elseif_part* else_part?
elseif_part     ::= "elseif" "(" expr ")" bloco
else_part       ::= "else" bloco

switch_cmd      ::= "switch" "(" expr ")" "{" switch_case* "}"
switch_case     ::= "case" expr ":" comando* | "default" ":" comando*

while_cmd       ::= "while" "(" expr ")" bloco
do_while_cmd    ::= "do" bloco "while" "(" expr ")" ";"
for_cmd         ::= "for" "(" expr? ";" expr? ";" expr? ")" bloco
foreach_cmd     ::= "foreach" "(" expr "as" (VAR "=>" VAR | VAR) ")" bloco

try_cmd         ::= "try" bloco catch_clause* finally_clause?
catch_clause    ::= "catch" "(" ID VAR ")" bloco
finally_clause  ::= "finally" bloco
throw_cmd       ::= "throw" expr ";"

return_cmd      ::= "return" expr? ";"
yield_cmd       ::= "yield" (expr ("=>" expr)?)? ";"
break_cmd       ::= "break" ";"
continue_cmd    ::= "continue" ";"

func_decl       ::= "function" ID "(" param_list? ")" return_type? bloco
param_list      ::= param ("," param)* ","?
param           ::= VISIBILITY? type_hint? "&"? VAR ("=" expr)?
type_hint       ::= ID
return_type     ::= ":" type_hint

class_decl      ::= "abstract"? "class" ID ("extends" ID)? "{" class_member* "}"
class_member    ::= abstract_method | method_decl | prop_decl
abstract_method ::= "abstract" VISIBILITY "function" ID "(" param_list? ")" return_type? ";"
method_decl     ::= VISIBILITY? "function" ID "(" param_list? ")" return_type? bloco
prop_decl       ::= VISIBILITY type_hint? VAR ("=" expr)? ";"

bloco           ::= "{" comando* "}"
expr_stmt       ::= expr ";"
empty_stmt      ::= ";"

expr            ::= expr_low_or
expr_low_or     ::= expr_low_and | expr_low_or "or" expr_low_and
expr_low_and    ::= expr_assign  | expr_low_and "and" expr_assign
expr_assign     ::= expr_ternary | expr_ternary ASSIGN_OP expr_assign | arrow_func
expr_ternary    ::= expr_or      | expr_or "?" expr ":" expr_ternary
expr_or         ::= expr_and     | expr_or "||" expr_and
expr_and        ::= expr_eq      | expr_and "&&" expr_eq
expr_eq         ::= expr_rel     | expr_eq ("===" | "!==" | "==" | "!=") expr_rel
expr_rel        ::= expr_concat  | expr_rel ("<=" | ">=" | "<" | ">") expr_concat
expr_concat     ::= expr_add     | expr_concat "." expr_add
expr_add        ::= expr_mul     | expr_add ("+" | "-") expr_mul
expr_mul        ::= expr_unary   | expr_mul ("*" | "/" | "%") expr_unary
expr_unary      ::= ("!" | "+" | "-" | "++" | "--") expr_unary | expr_postfix
expr_postfix    ::= atomo
                  | expr_postfix "(" call_args? ")"
                  | expr_postfix "->" ID
                  | expr_postfix "[" expr "]"
                  | expr_postfix ("++" | "--")

call_args       ::= "..." | arg ("," arg)* ","?
arg             ::= NAMED_ARG_KEY expr | expr

atomo           ::= INT | FLOAT | DQ_STRING | SQ_STRING | BOOL | NULL | VAR | ID
                  | array_lit | match_expr | closure_expr | new_expr | "(" expr ")"
array_lit       ::= "[" (array_item ("," array_item)* ","?)? "]"
array_item      ::= expr "=>" expr | expr
match_expr      ::= "match" "(" expr ")" "{" (match_arm ("," match_arm)* ","?)? "}"
match_arm       ::= "default" "=>" expr | expr ("," expr)* "=>" expr
arrow_func      ::= "fn" "(" param_list? ")" return_type? "=>" expr_assign
closure_expr    ::= "function" "(" param_list? ")" use_clause? return_type? bloco
use_clause      ::= "use" "(" ("&"? VAR ("," "&"? VAR)*) ")"
new_expr        ::= "new" ID "(" call_args? ")"
```

---

## 6. Mapeamento Semântico PHP 8.2+ → C++20

| Recurso PHP (Origem) | Estratégia no Analisador Semântico / Gerador | Código C++20 Resultante |
| :--- | :--- | :--- |
| Variáveis *case-sensitive* e funções *case-insensitive* (Ex. 01) | Tabela de funções indexada em minúsculas; variáveis preservam caixa exata | `taxaCalculada` ≠ `TAXACALCULADA`; `PROCESSARFATURAMENTO(...)` → `processarFaturamento(...)` |
| Tipagem dinâmica com retipagem (Ex. 02) | Variáveis de tipo único usam tipos nativos (`int`, `double`, `std::string`); variáveis retipadas promovem-se a `PhpVar` | `php_rt::PhpVar dadoDinamico = 42; dadoDinamico = std::string("...");` |
| Escopo estático vs. pilha (Ex. 03) | Mapeamento direto de armazenamento estático local | `static int requisicoes = 0;` |
| Constantes `const` e `define()` (Ex. 04) | `const` promovido ao escopo global; `define()` avaliado em runtime no ponto de declaração | `const std::string VERSAO_TRANSPILADOR = ...;` / `const double TIMESTAMP_INICIALIZACAO = php_rt::microtime(true);` |
| Variáveis globais explícitas `global` (Ex. 05) | *Hoisting* automático de variáveis globais referenciadas em funções | `int fatorMutavel{};` no escopo global |
| Expressão `match` (Ex. 06) | Síntese como expressão lambda imediatamente invocada (IIFE) | `[&]() -> std::string { if (...) return ...; else return ...; }()` |
| Parâmetros default e nomeados (Ex. 07) | Reordenação estática de argumentos nomeados e preenchimento de defaults na compilação | `configurarAmbienteCompilacao("scanner.php", 3, false)` |
| Passagem por valor e por referência `&` (Ex. 08) | Mapeamento 1-para-1 para referências nativas de C++ | `void passagemPorReferencia(int& x)` |
| *First-class callables* e `callable` (Ex. 09) | Parâmetro `callable` vira parâmetro de *template*; `f(...)` vira lambda de encaminhamento perfeito | `template <typename Fn_estrategia>` e `[](auto&&... __args) { return codificarHex(...); }` |
| *Arrow functions* `fn(...) => ...` (Ex. 10) | Captura automática por valor `[=]` | `[=](int valor) -> int { return (valor * multiplicador); }` |
| *Closures* com `use (&$var)` escapando da função (Ex. 11) | **Análise de Escape:** variáveis locais capturadas por `&` são alocadas em heap via `std::shared_ptr` (evita *dangling references*) | `auto sequencial = std::make_shared<int>(0);` + `[prefixo, sequencial]() -> std::string { (*sequencial)++; ... }` |
| Corrotinas `yield` / `Generator` (Ex. 12) | **Corrotinas nativas C++20 (`<coroutine>`):** suspensão cooperativa real com `co_yield` | `php_rt::Generator<int, std::string>` com `co_yield std::make_pair(linha, ...)` |
| Classes abstratas, *constructor property promotion* e polimorfismo (Ex. 13) | Métodos virtuais puros (`= 0`), `override`, `std::shared_ptr` e cálculo de **Ancestral Comum Mínimo (LCA)** para vetores polimórficos | `std::vector<std::shared_ptr<NodoAST>>` |
| `try / catch / finally` e exceções customizadas (Ex. 14) | Herança de `php_rt::Exception` + guarda **RAII** `php_rt::Finally` garantindo execução do `finally` em qualquer fluxo de saída | `{ php_rt::Finally __finally_1([&]() { ... }); try { ... } catch (const ErroSemanticoException& e) { ... } }` |
| Asserções defensivas e `var_dump` (Ex. 15) | `php_rt::php_assert` (lança `AssertionError`) e sobrecargas de `php_rt::var_dump` | `php_rt::php_assert((posicaoMemoria > 0), ...);` |

---

## 7. Cobertura dos Comandos Exigidos na 3ª Avaliação

| Requisito do Enunciado | Suporte no Transpilador | Validação em Testes |
| :--- | :--- | :--- |
| Declaração/atribuição de variáveis | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, `.=`, `static`, `global`, `const`, tipagem estática e dinâmica | `test_01`–`test_05`, `test_src_teste_php_*` |
| Entrada e saída padrão | `readline()` → `php_rt::readline()` (`std::getline`) e `echo` → `std::cout << ...` | `test_src_teste_php_aprovado`, `test_src_teste_php_recuperacao` |
| Expressões aritméticas (4 operações + módulo) | `+`, `-`, `*`, `/`, `%`, unário `-`/`+`, `++`/`--` | `test_extra_expressoes_aritmeticas_e_logicas`, `test_01`, `test_05` |
| Expressões lógicas (E, OU e NÃO) | `&&`, `and`, `\|\|`, `or`, `!` | `test_extra_expressoes_aritmeticas_e_logicas`, `test_src_teste_php_*` |
| Comandos condicionais | `if / elseif / else`, `switch / case / default`, `match`, ternário `? :` | `test_06`, `test_07`, `test_extra_for_dowhile_switch_elseif` |
| Comandos de repetição | `while`, `do-while`, `for`, `foreach` (valor e chave=>valor), `break`, `continue` | `test_12`, `test_13`, `test_src_teste_php_*`, `test_extra_for_dowhile_switch_elseif` |
| Funções com parâmetros posicionais e nomeados | Parâmetros tipados/não-tipados, opcionais (*default*), por referência (`&`), nomeados (`nome: valor`), lambdas, closures e geradores | `test_01`, `test_07`, `test_08`, `test_09`, `test_10`, `test_11`, `test_12` |

---

## 8. Instruções de Instalação, Execução e Testes

### 8.1 Pré-requisitos
* **Python 3.10+** e dependência `lark` (`requirements.txt`)
* **Compilador C++20:** `g++` 11+ (testado com `g++ 13.3.0`)
* **PHP CLI 8.2+** (opcional, apenas para comparação de equivalência na suíte de testes E2E)

### 8.2 Instalação do Ambiente
```bash
git clone https://github.com/Roquizito/Compiladores_Grupo8_PHP.git
cd Compiladores_Grupo8_PHP

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 8.3 Executando o Transpilador
```bash
# 1. Apenas transpilar PHP -> C++20
python3 src/transpilador.py exemplos_origem/13_heranca_polimorfismo.php build/ex13.cpp

# 2. Transpilar, compilar com g++ -std=c++20 e executar o binário nativo
python3 src/transpilador.py exemplos_origem/12_corrotinas_geradores.php build/ex12.cpp --run

# 3. Inspecionar a análise léxica (--tokens) e a árvore sintática (--ast)
python3 src/transpilador.py exemplos_origem/01_nomes_identificadores.php build/ex01.cpp --tokens --ast

# 4. Gerar arquivo C++20 totalmente autossuficiente (sem necessidade da flag -I)
python3 src/transpilador.py exemplos_origem/11_closures_escopo_lexico.php build/ex11_standalone.cpp --embed-runtime
g++ -std=c++20 build/ex11_standalone.cpp -o build/ex11_standalone && ./build/ex11_standalone
```

### 8.4 Executando a Suíte Completa de Testes
```bash
python3 -m unittest discover -s tests -v
```

### 8.5 Resultado da Validação dos 15 Exemplos da 1ª Unidade + `src/teste.php`
Todos os **49 testes automatizados** (25 unitários + 24 integração end-to-end) foram aprovados com **100% de equivalência de saída** entre o interpretador oficial **PHP 8.3** e os executáveis nativos gerados em **C++20**:

| Módulo Validado | Transpilação | Compilação `g++ -std=c++20` | Saída C++20 vs PHP 8.3 |
| :--- | :---: | :---: | :---: |
| `01_nomes_identificadores.php` | OK | OK | Idêntica |
| `02_vinculacao_tipagem.php` | OK | OK | Idêntica |
| `03_escopo_tempo_vida.php` | OK | OK | Idêntica |
| `04_constantes_imutabilidade.php` | OK | OK | Equivalente (timestamp dinâmico) |
| `05_expressoes_efeitos_colaterais.php` | OK | OK | Idêntica |
| `06_comandos_protegidos.php` | OK | OK | Idêntica |
| `07_subprogramas_perfil.php` | OK | OK | Idêntica |
| `08_passagem_parametros.php` | OK | OK | Idêntica |
| `09_funcoes_delegadas.php` | OK | OK | Idêntica |
| `10_funcoes_lambda_arrow.php` | OK | OK | Idêntica |
| `11_closures_escopo_lexico.php` | OK | OK | Idêntica |
| `12_corrotinas_geradores.php` | OK | OK | Idêntica |
| `13_heranca_polimorfismo.php` | OK | OK | Idêntica |
| `14_tratamento_excecoes.php` | OK | OK | Idêntica |
| `15_assercoes_defensivas.php` | OK | OK | Idêntica |
| `src/teste.php` (aprovado + recuperação via `stdin`) | OK | OK | Idêntica |

---

## 9. Processo de Construção (Issues e Commits)
O histórico completo de issues planejadas, critérios de aceitação e rastreabilidade com os commits incrementais (`Closes #N`) encontra-se documentado em [`docs/ISSUES.md`](ISSUES.md) e nos templates de issue em `.github/ISSUE_TEMPLATE/`.
