

**Universidade do Estado do Rio Grande do Norte (UERN)**  
**Faculdade de Ciências Exatas e Naturais**  
**Departamento de Informática**  
**Curso de Ciência da Computação**  
**Compiladores e Paradigmas de Programação**  
**Professor Dr. Sebastião E. Alves Filho**

**Relatório Técnico \- Projeto Final:**  
**Transpilador PHP para C++**

**Componentes do Grupo 8:**  
Estela Viana Santos  
Eduardo Estevam Carvalho  
Roque Crisóstomo Gabriel Neto  
Pâmela Wallesca Fernandes Alves  
Vinicius Samuel Gomes Miranda

1. **Visão Geral e Justificativa**

Este projeto apresenta a implementação de um transpilador (source-to-source compiler) desenvolvido em Python com a biblioteca Lark, capaz de traduzir programas escritos em PHP (linguagem de origem) para C++ (linguagem de destino).

**1.1 Justificativa Técnica**  
O PHP é uma linguagem multiparadigma amplamente utilizada no desenvolvimento web, caracterizada por tipagem dinâmica com suporte opcional à verificação estrita (declare(strict\_types=1)) e execução baseada em máquina virtual interpretada (*Zend Engine*). Embora proporcione alta produtividade na prototipação, rotinas computacionalmente intensivas em PHP sofrem penalidades de desempenho decorrentes da geração e interpretação de *opcodes* e da verificação dinâmica de tipos em tempo de execução.

A tradução de PHP 8.2+ para C++20 traz vantagens práticas importantes:

*  **Ganho 	de Desempenho Nativo:** o 	código C++20 gerado é compilado diretamente para código de 	máquina nativo (g++ 	\-std=c++20 \-O2), 	eliminando o *overhead* 	da máquina virtual e habilitando otimizações agressivas de 	backend, como *inlining*, 	propagação de constantes e eliminação de código morto.  
* **Precedente 	Consolidado na Indústria:** a 	viabilidade prática da transpilação PHP → C++ foi 	historicamente comprovada em larga escala pela Meta (Facebook) com o 	*HipHop 	for PHP (HPHPc)*, 	que convertia bases de código PHP de produção em C++ nativo para 	reduzir drasticamente o consumo de CPU em servidores de alta 	demanda.  
* **Análise 	Semântica e Segurança de Tipos:** durante 	a tradução, o compilador executa inferência estática de tipos 	(int, 	double, 	std::string, 	bool, 	std::vector\<T\>, 	std::shared\_ptr\<T\>), 	promovendo automaticamente para o tipo dinâmico php\_rt::PhpVar 	(baseado em std::variant) 	apenas variáveis que sofrem retipagem em tempo de execução.  
* **Abrangência 	Multiparadigma e Portabilidade:** além 	de viabilizar a reutilização de algoritmos PHP em sistemas nativos 	e embarcados, o transpilador contempla integralmente os paradigmas 	estudados na disciplina — imperativo, funcional (lambdas, 	*closures*, 	*first-class 	callables*), 	orientado a objetos (classes abstratas, herança e polimorfismo), 	tratamento de exceções e corrotinas cooperativas via \<coroutine\>.  
2. **Arquitetura do Transpilador**

O sistema segue uma abordagem ascendente (Bottom-Up) baseada em um analisador sintático LALR(1), organizado em cinco etapas principais:

1. **Análise Léxica e Sintática (src/gramatica.lark \+ src/parser.py):** realiza a tokenização contextual com prioridades explícitas (.3 \> .2 \> .1) e constrói a árvore sintática concreta por meio de Lark(grammar, parser="lalr"), suportando ainda decodificação de sequências de escape e interpolação de expressões ({\$expr} e \$var) em strings de aspas duplas.  
2. **Construção 	da AST Tipada (src/ast\_nodes.py \+ ASTBuilder):** um Transformer percorre a árvore concreta de baixo para cima e produz uma Árvore Sintática abstrata fortemente tipada via dataclasses Python (declarações, comandos, expressões, classes, closures, match e yield), passível de inspeção textual pela flag \--ast.  
3. **Análise Semântica e Tabela de Símbolos (src/semantic.py):** executa múltiplas passagens sobre a AST mantendo escopos hierárquicos (global, funções, métodos, classes e closures). Realiza resolução case-insensitive 	de funções/classes (preservando sensibilidade a caixa em 	variáveis), detecção de retipagem dinâmica (PhpVar), hoisting de variáveis global, 	reordenação estática de argumentos nomeados com preenchimento de valores default, análise de escape para closures com captura &\$var 	(alocação segura em heap via std::shared\_ptr), cálculo de Ancestral Comum Mínimo (LCA) para coleções polimórficas e identificação de funções geradoras.  
4. **Geração de Código C++20 e Runtime (src/codegen.py \+ src/runtime/php\_runtime.hpp):** sintetiza código C++20 estruturado e indentado, organizando cabeçalhos, classes, constantes globais, variáveis promovidas, funções/templates/corrotinas e int main(), apoiado por uma biblioteca header-only sem dependências externas.  
5. **Interface CLI e Compilação Nativa (src/transpilador.py):** orquestra todas as fases em linha de comando, oferecendo inspeção léxica (--tokens), inspeção sintática (--ast), geração de arquivo C++ autossuficiente (--embed-runtime), compilação automática via g++ (--compile) e execução direta do binário nativo (--run).

   **Tabela 1 — Organização modular dos arquivos do projeto.**

| Módulo / Diretório | Responsabilidade Principal |
| :---- | :---- |
| src/gramatica.lark | Especificação léxica (tokens e prioridades) e gramática EBNF LALR(1) livre de conflitos. |
| src/ast\_nodes.py | Definição dos nós tipados da AST (comandos, declarações, POO, expressões e literais). |
| src/parser.py | Frontend léxico/sintático, decodificação/interpolação de strings e construtor da AST. |
| src/semantic.py | Tabela de símbolos, inferência de tipos, named arguments, escape analysis e LCA. |
| src/codegen.py | Gerador de código C++20 idiomático (funções, templates, classes, RAII e corrotinas). |
| src/runtime/php\_runtime.hpp | Runtime header-only C++20: PhpVar, AssocArray\<K,V\>, Generator\<K,V\>, Exception, Finally e built-ins PHP. |
| src/transpilador.py | CLI principal (--tokens, \--ast, \--compile, \--run, \--embed-runtime). |
| exemplos\_origem/ | 15 programas canônicos em PHP elaborados na 1ª unidade \+ documentação temática. |
| tests/ | Suíte automatizada com 49 testes (léxico, sintático, semântico, codegen e E2E). |
| docs/ | Documentação técnica (DOCUMENTACAO\_TRANSPILADOR.md) e rastreabilidade (ISSUES.md). |

3. **Análise Léxica (Tokens Suportados)**

A análise léxica reconhece literais, identificadores, operadores, delimitadores e palavras reservadas do subconjunto PHP definido. Para evitar conflitos léxicos entre identificadores genéricos (ID) e palavras-chave (como true, false, null, and, or, abstract e modificadores de visibilidade) utilizam fronteiras de palavra (\\b) para não colidir com identificadores que os contenham como prefixo (por exemplo, ordenar, \$android ou \$trueValue).

**Tabela 2 — Especificação completa dos tokens reconhecidos pela análise léxica (src/gramatica.lark).**

| Categoria | Token / Prioridade | Padrão Léxico / Expressão Regular | Exemplos |
| :---- | :---- | :---- | :---- |
| **Delimitadores PHP** | PHP\_OPEN, PHP\_CLOSE | "\<?php", "?\>" | \<?php, ?\> |
| **Palavras Reservadas (Estruturais)** | Literais da gramática | "declare", "const", "static", "global", "function", "fn", "use", "class", "extends", "new", "echo", "if", "elseif", "else", "switch", "case", "default", "match", "while", "do", "for", "foreach", "as", "break", "continue", "return", "yield", "try", "catch", "finally", "throw" | if, elseif, match, foreach, yield, try |
| **Modificadores POO** | ABSTRACT.2, VISIBILITY.2 | /\\babstract\\b/ ; /\\b(?:public\|protected\|private)\\b/ | abstract, public, protected, private |
| **Literais Inteiros** | INT | /\\d+/ | 0, 42, 1024 |
| **Literais Reais** | FLOAT.2 | /\\d+\\.\\d+/ | 0.15, 7.0, 100.0 |
| **Literais Booleanos** | BOOL.2 | /\\b(?:true\|false)\\b/ | true, false |
| **Literal Nulo** | NULL.2 | /\\bnull\\b/ | null |
| **Strings (Aspas Duplas)** | DQ\_STRING | /"(?:\\\\.\|\[^"\\\\\])\*"/ (suporta escapes e interpolação {\$expr}) | "Valor: {\$x}\\n" |
| **Strings (Aspas Simples)** | SQ\_STRING | /'(?:\\\\.\|\[^'\\\\\])\*'/ (literal sem interpolação) | '/^\[a-zA-Z\_\]\\w\*\$/' |
| **Variáveis PHP** | VAR | /\\\$\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*/ (case-sensitive) | \$nota1, \$taxaCalculada |
| **Identificadores e Tipos** | ID | /\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*/ (funções, classes, tipos, constantes) | calcularMedia, NodoAST, int, Generator |
| **Chave de Arg. Nomeado** | NAMED\_ARG\_KEY.3 | /\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*:(?\!:)/ | emitirAvisos:, nivelOtimizacao: |
| **Operadores Aritméticos** | OP\_ADD, OP\_MUL, INC\_DEC.3 | "+" \| "-", "\*" \| "/" \| "%", "++" \| "--" | \+, \-, \*, /, %, \++, \-- |
| **Operadores Relacionais / Igualdade** | OP\_EQ.3, OP\_REL.2 | "===" \| "\!==" \| "==" \| "\!=" ; "\<=" \| "\>=" \| "\<" \| "\>" | \===, \!==, \==, \>=, \<= |
| **Operadores Lógicos** | OP\_AND.2, KW\_AND.2, OP\_OR.2, KW\_OR.2, OP\_UNARY | "&&", /\\band\\b/, "\|\|", /\\bor\\b/, "\!" | &&, and, \|\|, or, \! |
| **Atribuição e Concatenação** | ASSIGN\_OP.2, OP\_CONCAT | "+=" \| "-=" \| "\*=" \| "/=" \| "%=" \| ".=" \| "=", "." | \=, \+=, .=, . |
| **Operadores Especiais** | ELLIPSIS.3, DOUBLE\_ARROW.3, ARROW.3, AMP | "...", "=\>", "-\>", "&" | fn(...), \$k \=\> \$v, \$obj-\>m(), &\$x |
| **Pontuação e Delimitadores** | Literais | "(", ")", "{", "}", "\[", "\]", ",", ";", ":", "?" | ( ), { }, \[ \], ;, ? : |
| **Ignorados (Descarte)** | WS, COMMENT | common.WS ; /\\/\\/\[^\\n\]\*/ \| /\#\[^\\n\]\*/ \| /\\/\\\*\[\\s\\S\]\*?\\\*\\// | // linha, \# shell, /\* bloco \*/ |

4. **Análise Sintática (Gramática)**

A análise sintática emprega uma gramática livre de contexto em notação EBNF estendida do Lark, verificada sob o modo determinístico **LALR(1)** com **zero conflitos shift/reduce e zero conflitos reduce/reduce**. A estratificação das produções de expressão em 14 níveis garante aderência rigorosa à precedência e associatividade do PHP 8.2+ (Tabela 4), incluindo a distinção clássica entre os operadores lógicos simbólicos (&&, \|\|) e textuais de baixa precedência (and, or).

**Tabela 3 — Hierarquia de precedência e associatividade de expressões (da menor para a maior).**

| Nível | Produção Gramatical | Operadores / Construtos | Associatividade |
| :---: | :---- | :---- | :---: |
| 1 | expr\_low\_or | or | Esquerda |
| 2 | expr\_low\_and | and | Esquerda |
| 3 | expr\_assign | \=, \+=, \-=, \*=, /=, %=, .=, fn(...) \=\> ... | Direita |
| 4 | expr\_ternary | ? : | Direita |
| 5 | expr\_or | \|\| | Esquerda |
| 6 | expr\_and | && | Esquerda |
| 7 | expr\_eq | \==, \!=, \===, \!== | Esquerda |
| 8 | expr\_rel | \<, \<=, \>, \>= | Esquerda |
| 9 | expr\_concat | . | Esquerda |
| 10 | expr\_add | \+, \- | Esquerda |
| 11 | expr\_mul | \*, /, % | Esquerda |
| 12 | expr\_unary | \!, \+, \-, \++x, \--x | Direita |
| 13 | expr\_postfix | f(...), obj-\>m, arr\[i\], x++, x-- | Esquerda |
| 14 | atomo | Literais, VAR, ID, \[...\], match, function(...), new, (expr) | — |

**4.1 Especificação Formal (gramatica.lark)**  
A listagem a seguir apresenta integralmente a gramática EBNF e a seção de tokens definidas em src/gramatica.lark, exatamente conforme utilizadas pelo parser LALR(1) em tempo de execução:

// \============================================================================  
// Gramática EBNF LALR(1) — Transpilador PHP 8.2+ \-\> C++20  
// Compiladores e Paradigmas de Programação (UERN 2026.2) — Grupo 8  
// \============================================================================  
   
start: PHP\_OPEN comando\* PHP\_CLOSE?  
   
// \--- Comandos e Declarações \---  
?comando: declare\_cmd  
        \| const\_decl  
        \| static\_decl  
        \| global\_decl  
        \| func\_decl  
        \| class\_decl  
        \| echo\_cmd  
        \| if\_cmd  
        \| switch\_cmd  
        \| while\_cmd  
        \| do\_while\_cmd  
        \| for\_cmd  
        \| foreach\_cmd  
        \| try\_cmd  
        \| throw\_cmd  
        \| return\_cmd  
        \| yield\_cmd  
        \| break\_cmd  
        \| continue\_cmd  
        \| expr\_stmt  
        \| empty\_stmt  
   
declare\_cmd: "declare" "(" ID "=" expr ")" ";"  
const\_decl: "const" ID "=" expr ";"  
static\_decl: "static" VAR ("=" expr)? ";"  
global\_decl: "global" VAR ("," VAR)\* ";"  
   
// Saída padrão  
echo\_cmd: "echo" expr ("," expr)\* ";"  
   
// Condicionais  
if\_cmd: "if" "(" expr ")" bloco elseif\_part\* else\_part?  
elseif\_part: "elseif" "(" expr ")" bloco  
else\_part: "else" bloco  
   
switch\_cmd: "switch" "(" expr ")" "{" switch\_case\* "}"  
switch\_case: "case" expr ":" comando\*   \-\> case\_branch  
           \| "default" ":" comando\*     \-\> default\_branch  
   
// Repetição  
while\_cmd: "while" "(" expr ")" bloco  
do\_while\_cmd: "do" bloco "while" "(" expr ")" ";"  
for\_cmd: "for" "(" for\_init ";" for\_cond ";" for\_update ")" bloco  
for\_init: expr?  
for\_cond: expr?  
for\_update: expr?  
foreach\_cmd: "foreach" "(" expr "as" foreach\_target ")" bloco  
foreach\_target: VAR DOUBLE\_ARROW VAR    \-\> foreach\_kv  
              \| VAR                     \-\> foreach\_val  
   
// Exceções  
try\_cmd: "try" bloco catch\_clause\* finally\_clause?  
catch\_clause: "catch" "(" ID VAR ")" bloco  
finally\_clause: "finally" bloco  
throw\_cmd: "throw" expr ";"  
   
// Fluxo e Corrotinas  
return\_cmd: "return" expr? ";"  
yield\_cmd: "yield" expr DOUBLE\_ARROW expr ";" \-\> yield\_kv  
         \| "yield" expr ";"                   \-\> yield\_val  
         \| "yield" ";"                        \-\> yield\_empty  
break\_cmd: "break" ";"  
continue\_cmd: "continue" ";"  
   
// Declaração de Funções  
func\_decl: "function" ID "(" param\_list? ")" return\_type? bloco  
param\_list: param ("," param)\* ","?  
param: VISIBILITY? type\_hint? AMP? VAR ("=" expr)?  
type\_hint: ID  
return\_type: ":" type\_hint  
   
// Programação Orientada a Objetos  
class\_decl: ABSTRACT? "class" ID ("extends" ID)? "{" class\_member\* "}"  
?class\_member: abstract\_method  
             \| method\_decl  
             \| prop\_decl  
abstract\_method: ABSTRACT VISIBILITY "function" ID "(" param\_list? ")" return\_type? ";"  
method\_decl: VISIBILITY? "function" ID "(" param\_list? ")" return\_type? bloco  
prop\_decl: VISIBILITY type\_hint? VAR ("=" expr)? ";"  
   
// Bloco e Expressão como Comando  
bloco: "{" comando\* "}"  
expr\_stmt: expr ";"  
empty\_stmt: ";"  
   
// \============================================================================  
// EXPRESSÕES (Ordem de Precedência: menor para maior)  
// \============================================================================  
?expr: expr\_low\_or  
   
?expr\_low\_or: expr\_low\_and  
            \| expr\_low\_or KW\_OR expr\_low\_and        \-\> op\_binaria  
   
?expr\_low\_and: expr\_assign  
             \| expr\_low\_and KW\_AND expr\_assign      \-\> op\_binaria  
   
?expr\_assign: expr\_ternary  
            \| expr\_ternary ASSIGN\_OP expr\_assign    \-\> assign\_expr  
            \| arrow\_func  
   
?expr\_ternary: expr\_or  
             \| expr\_or "?" expr ":" expr\_ternary    \-\> ternary\_expr  
   
?expr\_or: expr\_and  
        \| expr\_or OP\_OR expr\_and                    \-\> op\_binaria  
   
?expr\_and: expr\_eq  
         \| expr\_and OP\_AND expr\_eq                  \-\> op\_binaria  
   
?expr\_eq: expr\_rel  
        \| expr\_eq OP\_EQ expr\_rel                    \-\> op\_binaria  
   
?expr\_rel: expr\_concat  
         \| expr\_rel OP\_REL expr\_concat              \-\> op\_binaria  
   
?expr\_concat: expr\_add  
            \| expr\_concat OP\_CONCAT expr\_add        \-\> op\_binaria  
   
?expr\_add: expr\_mul  
         \| expr\_add OP\_ADD expr\_mul                 \-\> op\_binaria  
   
?expr\_mul: expr\_unary  
         \| expr\_mul OP\_MUL expr\_unary               \-\> op\_binaria  
   
?expr\_unary: OP\_UNARY expr\_unary                    \-\> op\_unaria  
           \| OP\_ADD expr\_unary                      \-\> op\_unaria  
           \| INC\_DEC expr\_unary                     \-\> pre\_inc\_dec  
           \| expr\_postfix  
   
?expr\_postfix: atomo  
             \| expr\_postfix "(" call\_args? ")"           \-\> call\_expr  
             \| expr\_postfix ARROW ID                     \-\> prop\_access  
             \| expr\_postfix "\[" expr "\]"                 \-\> index\_access  
             \| expr\_postfix INC\_DEC                      \-\> post\_inc\_dec  
   
// Argumentos de chamada (posicionais, nomeados ou first-class callable '...')  
?call\_args: ELLIPSIS                                \-\> first\_class\_callable  
          \| arg\_list  
arg\_list: arg ("," arg)\* ","?  
?arg: NAMED\_ARG\_KEY expr                            \-\> named\_arg  
    \| expr                                          \-\> pos\_arg  
   
// Expressões Primárias / Átomos  
?atomo: INT                                         \-\> lit\_int  
      \| FLOAT                                       \-\> lit\_float  
      \| DQ\_STRING                                   \-\> lit\_dq\_string  
      \| SQ\_STRING                                   \-\> lit\_sq\_string  
      \| BOOL                                        \-\> lit\_bool  
      \| NULL                                        \-\> lit\_null  
      \| VAR                                         \-\> var\_ref  
      \| ID                                          \-\> id\_ref  
      \| array\_lit  
      \| match\_expr  
      \| closure\_expr  
      \| new\_expr  
      \| "(" expr ")"  
   
// Literais de Array  
array\_lit: "\[" array\_items? "\]"  
array\_items: array\_item ("," array\_item)\* ","?  
?array\_item: expr DOUBLE\_ARROW expr                 \-\> array\_kv  
           \| expr                                   \-\> array\_val  
   
// Expressão Match (Guarded Commands — PHP 8+)  
match\_expr: "match" "(" expr ")" "{" match\_arms? "}"  
match\_arms: match\_arm ("," match\_arm)\* ","?  
?match\_arm: "default" DOUBLE\_ARROW expr             \-\> match\_default  
          \| match\_conds DOUBLE\_ARROW expr           \-\> match\_case  
match\_conds: expr ("," expr)\*  
   
// Arrow Functions e Closures  
arrow\_func: "fn" "(" param\_list? ")" return\_type? DOUBLE\_ARROW expr\_assign  
closure\_expr: "function" "(" param\_list? ")" use\_clause? return\_type? bloco  
use\_clause: "use" "(" use\_var ("," use\_var)\* ")"  
use\_var: AMP VAR                                    \-\> use\_ref  
       \| VAR                                        \-\> use\_val  
   
// Instanciação de Objetos  
new\_expr: "new" ID "(" call\_args? ")"  
   
// \============================================================================  
// ESPECIFICAÇÃO LÉXICA (TOKENS E PRIORIDADES)  
// \============================================================================  
   
// Delimitadores PHP  
PHP\_OPEN: "\<?php"  
PHP\_CLOSE: "?\>"  
   
// Palavras-chave com semântica de operador ou modificador  
ABSTRACT.2: /\\babstract\\b/  
VISIBILITY.2: /\\b(?:public\|protected\|private)\\b/  
KW\_OR.2: /\\bor\\b/  
KW\_AND.2: /\\band\\b/  
BOOL.2: /\\b(?:true\|false)\\b/  
NULL.2: /\\bnull\\b/  
   
// Chave de argumento nomeado (ex.: emitirAvisos: false) — evita conflito LALR(1) com ternário  
NAMED\_ARG\_KEY.3: /\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*:(?\!:)/  
   
// Operadores (multi-caractere com prioridade mais alta)  
ELLIPSIS.3: "..."  
DOUBLE\_ARROW.3: "=\>"  
ARROW.3: "-\>"  
INC\_DEC.3: "++" \| "--"  
OP\_EQ.3: "===" \| "\!==" \| "==" \| "\!="  
OP\_REL.2: "\<=" \| "\>=" \| "\<" \| "\>"  
OP\_OR.2: "\|\|"  
OP\_AND.2: "&&"  
ASSIGN\_OP.2: "+=" \| "-=" \| "\*=" \| "/=" \| "%=" \| ".=" \| "="  
OP\_CONCAT: "."  
OP\_ADD: "+" \| "-"  
OP\_MUL: "\*" \| "/" \| "%"  
OP\_UNARY: "\!"  
AMP: "&"  
   
// Literais  
FLOAT.2: /\\d+\\.\\d+/  
INT: /\\d+/  
DQ\_STRING: /"(?:\\\\.\|\[^"\\\\\])\*"/  
SQ\_STRING: /'(?:\\\\.\|\[^'\\\\\])\*'/  
   
// Identificadores  
VAR: /\\\$\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*/  
ID: /\[a-zA-Z\_\]\[a-zA-Z0-9\_\]\*/  
   
// Comentários e Espaços em Branco (ignorados pelo parser)  
COMMENT: /\\/\\/\[^\\n\]\*/ \| /\#\[^\\n\]\*/ \| /\\/\\\*\[\\s\\S\]\*?\\\*\\//  
%import common.WS  
%ignore WS  
%ignore COMMENT

**4.2 Cobertura dos Requisitos Obrigatórios**  
A Tabela 4 relaciona cada comando obrigatório especificado no enunciado da 3ª avaliação com as produções gramaticais correspondentes, o suporte efetivamente implementado no transpilador e os testes automatizados que comprovam seu funcionamento.

**Tabela 4 — Matriz de aderência aos requisitos obrigatórios da 3ª avaliação.**

| Requisito do Enunciado | Produções / Recursos Suportados | Tradução C++20 | Validação em Testes |
| :---- | :---- | :---- | :---- |
| Declaração e atribuição de variáveis | assign\_expr (\=, \+=, \-=, \*=, /=, %=, .=), const\_decl, static\_decl, global\_decl | Declaração tipada na 1ª atribuição; reatribuição simples; PhpVar para retipagem. | test\_01–05, test\_src\_teste\_php\_\* |
| Entrada e saída padrão | readline() e echo\_cmd (com concatenação . e interpolação) | php\_rt::readline() (std::getline) e std::cout \<\< ... | test\_src\_teste\_php\_aprovado, test\_src\_teste\_php\_recuperacao |
| Expressões aritméticas (4 operações) | expr\_add, expr\_mul, expr\_unary: \+, \-, \*, /, %, \++, \-- | Expressões aritméticas parentetizadas respeitando precedência. | test\_extra\_expressoes\_aritmeticas\_e\_logicas |
| Expressões lógicas (E, OU e NÃO) | &&, and, \|\|, or, \! com precedências distintas (Lark LALR) | &&, \|\|, \! com precedência preservada por parênteses. | test\_lexer, test\_parser, test\_extra\_\* |
| Comandos condicionais | if / elseif / else, switch / case / default, match e ? : | if / else if / else, switch, lambda IIFE (match) e ternário. | test\_06, test\_extra\_for\_dowhile\_switch\_elseif |
| Comandos de repetição | while, do-while, for, foreach (valor e chave=\>valor), break/continue | while, do-while, for clássico e range-based for. | test\_12, test\_13, test\_extra\_for\_dowhile\_switch\_elseif |
| Funções (parâmetros posicionais e nomeados) | func\_decl, tipagem, defaults, &\$ref, nome: valor, fn, closures e yield | Funções/templates C++20, reordenação estática de named args e corrotinas. | test\_01, test\_07–12, test\_semantic\_codegen |

5. **Instruções de Instalação e Execução**

O código-fonte do projeto está disponível publicamente no GitHub ([https\://github.com/Roquizito/Compiladores\_Grupo8\_PHP](https://github.com/Roquizito/Compiladores_Grupo8_PHP)) e pode ser executado em ambientes Linux ou Windows (WSL/MinGW). Os requisitos básicos são:

* **Python 3.10 ou superior** (testado em Python 3.12.3) e biblioteca lark (testado em lark 1.3.1, especificada em requirements.txt);

* **Compilador C++20:** g++ versão 11 ou superior (testado em g++ 13.3.0) para compilação nativa dos arquivos .cpp gerados;

* **PHP CLI 8.2+ (opcional):** utilizado exclusivamente pela suíte de testes E2E (testado em PHP 8.3.6) para comparar automaticamente a saída do binário C++20 contra o interpretador oficial PHP.

**5.1 Clonagem e Configuração do Ambiente**

git clone https\://github.com/Roquizito/Compiladores\_Grupo8\_PHP.git  
cd Compiladores\_Grupo8\_PHP  
   
python3 \-m venv .venv  
source .venv/bin/activate  
pip install \-r requirements.txt

**5.2 Execução do Transpilador (CLI)**

O ponto de entrada do sistema é src/transpilador.py. Sem argumentos adicionais, o script transpila src/teste.php para src/teste.cpp. Também são oferecidas opções para inspeção das fases internas e compilação/execução integrada:

\# 1\. Transpilar arquivo PHP para C++20  
python3 src/transpilador.py src/teste.php build/teste.cpp  
   
\# 2\. Transpilar, compilar com g++ \-std=c++20 e executar o binário nativo  
python3 src/transpilador.py exemplos\_origem/12\_corrotinas\_geradores.php build/ex12.cpp \--run  
python3 src/transpilador.py exemplos\_origem/13\_heranca\_polimorfismo.php build/ex13.cpp \--run  
   
\# 3\. Inspecionar a Análise Léxica (--tokens) e a Análise Sintática (--ast)  
python3 src/transpilador.py exemplos\_origem/07\_subprogramas\_perfil.php build/ex07.cpp \--tokens \--ast  
   
\# 4\. Gerar arquivo C++20 autossuficiente (com php\_runtime.hpp embutido)  
python3 src/transpilador.py src/teste.php build/teste\_standalone.cpp \--embed-runtime  
g++ \-std=c++20 \-O2 build/teste\_standalone.cpp \-o build/teste\_standalone && ./build/teste\_standalone

**5.3 Execução da Suíte de Testes Automatizados**

Para validar integralmente as fases léxica, sintática, semântica, de geração de código e de equivalência de execução com o interpretador PHP, execute:

python3 \-m unittest discover \-s tests \-v

6. **Validação e Testes** 

A validação do transpilador foi conduzida em duas frentes complementares: (i) um conjunto de **25 testes unitários** isolando a análise léxica (tests/test\_lexer.py — 7 testes), a análise sintática e precedência na AST (tests/test\_parser.py — 6 testes), e a análise semântica e geração de código (tests/test\_semantic\_codegen.py — 12 testes); e (ii) **24 testes de integração ponta a ponta (E2E)** em tests/test\_e2e\_exemplos.py, que transpilam, compilam com g++ \-std=c++20 \-O2, executam o binário nativo e comparam sua saída padrão diretamente com a saída produzida pelo interpretador oficial PHP 8.3.6. Todos os **49 testes** foram executados e aprovados sem falhas.

**6.1 Código de Entrada**  
O programa src/teste.php exercita em conjunto os requisitos obrigatórios de função com parâmetros, entrada padrão via readline(), saída padrão via echo com concatenação, expressões aritméticas, expressões lógicas (&& e \!), estrutura condicional if/else e laço de repetição while:

\<?php  
function calcularMedia(\$n1, \$n2) {  
    \$media \= (\$n1 \+ \$n2) / 2;  
    return \$media;  
}  
   
echo "Digite a primeira nota: ";  
\$nota1 \= readline();  
   
echo "Digite a segunda nota: ";  
\$nota2 \= readline();  
   
\$resultado \= calcularMedia(\$nota1, \$nota2);  
echo "Media final: " . \$resultado;  
   
if (\$resultado \>= 7 && \!false) {  
    echo "Status: Aprovado\!";  
} else {  
    echo "Status: Em recuperacao.";  
}  
   
\$contador \= 1;  
while (\$contador \<= 3\) {  
    echo "Contagem: " . \$contador;  
    \$contador \= \$contador \+ 1;  
}  
?\>

**6.2 Código de Saída**  
Abaixo está o código C++20 gerado a partir do arquivo src/teste.php. Note como a função calcularMedia foi levada para o escopo global, enquanto variáveis com valores dinâmicos de readline() usam php\_rt::PhpVar. Além disso, as variáveis resultado e contador foram inferidas com tipos nativos (double e int) e a exibição utiliza php\_rt::to\_string:

// Código C++20 gerado automaticamente pelo Transpilador PHP 8.2+ \-\> C++20  
// Compiladores e Paradigmas de Programação (UERN 2026.2) — Grupo 8  
   
\#include "php\_runtime.hpp"  
   
double calcularMedia(double n1, double n2) {  
    double media \= php\_rt::div((n1 \+ n2), 2);  
    return media;  
}  
   
int main() {  
    std::cout \<\< "Digite a primeira nota: ";  
    php\_rt::PhpVar nota1 \= php\_rt::readline();  
    std::cout \<\< "Digite a segunda nota: ";  
    php\_rt::PhpVar nota2 \= php\_rt::readline();  
    double resultado \= calcularMedia(nota1, nota2);  
    std::cout \<\< "Media final: " \<\< php\_rt::to\_string(resultado);  
    if (((resultado \>= 7\) && (\!false))) {  
        std::cout \<\< "Status: Aprovado\!";  
    } else {  
        std::cout \<\< "Status: Em recuperacao.";  
    }  
    int contador \= 1;  
    while ((contador \<= 3)) {  
        std::cout \<\< "Contagem: " \<\< php\_rt::to\_string(contador);  
        contador \= (contador \+ 1);  
    }  
    return 0;  
}

Ao compilar e executar o binário gerado com entradas simuladas via stdin, obtém-se saída idêntica à do interpretador PHP 8.3 nos dois caminhos de decisão (aprovação e recuperação):

\# Entrada: "8\\n6\\n" (Aprovado)  
Digite a primeira nota: Digite a segunda nota: Media final: 7Status: Aprovado\!Contagem: 1Contagem: 2Contagem: 3  
   
\# Entrada: "5\\n4\\n" (Recuperação)  
Digite a primeira nota: Digite a segunda nota: Media final: 4.5Status: Em recuperacao.Contagem: 1Contagem: 2Contagem: 3

**6.3 Testes com Exemplos da 1a Unidade**  
	Para validar o projeto em cenários mais complexos, o transpilador foi testado com os **15 programas da 1ª unidade** (pasta exemplos\_origem/), além do src/teste.php e de sete casos de teste adicionais (cobrindo for, do-while, switch/case, elseif, arrays associativos, chamadas nomeadas e o modo \--embed-runtime). A compilação via g++ \-std=c++20 \-O2 \-Wall \-Wextra ocorreu sem erros em todos os casos (apenas com um aviso sobre uma variável não usada no Exemplo 03, presente no código PHP original).

**Tabela 5 — Resultados da validação end-to-end dos 15 exemplos da 1ª unidade e testes complementares.**

| Arquivo / Cenário | Conceito / Paradigma Validado | g++ C++20 | Saída vs PHP 8.3 |
| :---- | :---- | :---: | :---: |
| 01\_nomes\_identificadores.php | Sigil \$, variáveis case-sensitive e funções case-insensitive | OK | Idêntica |
| 02\_vinculacao\_tipagem.php | strict\_types=1, retipagem dinâmica (PhpVar) e gettype() | OK | Idêntica |
| 03\_escopo\_tempo\_vida.php | Variáveis locais de pilha vs armazenamento static | OK | Idêntica |
| 04\_constantes\_imutabilidade.php | const (compile-time) vs define()/microtime() (runtime) | OK | Equivalente (timestamp) |
| 05\_expressoes\_efeitos\_colaterais.php | Transparência referencial e mutação de estado via global | OK | Idêntica |
| 06\_comandos\_protegidos.php | Seleção múltipla com expressão match (guarded commands) | OK | Idêntica |
| 07\_subprogramas\_perfil.php | Assinaturas tipadas, parâmetros default e named arguments | OK | Idêntica |
| 08\_passagem\_parametros.php | Passagem por valor vs passagem por referência explícita (&) | OK | Idêntica |
| 09\_funcoes\_delegadas.php | First-class callables (f(...)) e delegação via callable | OK | Idêntica |
| 10\_funcoes\_lambda\_arrow.php | Arrow functions (fn \=\>), captura por valor e array\_map() | OK | Idêntica |
| 11\_closures\_escopo\_lexico.php | Closures com use (\$v, &\$ref) e escape analysis em heap | OK | Idêntica |
| 12\_corrotinas\_geradores.php | Corrotinas cooperativas com yield e C++20 \<coroutine\> | OK | Idêntica |
| 13\_heranca\_polimorfismo.php | Classes abstratas, property promotion, override e LCA | OK | Idêntica |
| 14\_tratamento\_excecoes.php | Hierarquia de exceções e try/catch/finally com RAII | OK | Idêntica |
| 15\_assercoes\_defensivas.php | Asserções defensivas (assert) e inspeção var\_dump() | OK | Idêntica |
| src/teste.php | Entrada padrão readline(), if/else, lógica e while (2 casos) | OK | Idêntica |
| Testes E2E Extras (7 casos) | for, do-while, switch int/string, elseif, divisão float, PhpVar, AssocArray, POO named args, yield, assert e \--embed-runtime | OK | Idêntica |

