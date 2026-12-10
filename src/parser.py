"""Frontend Léxico e Sintático (Lark LALR(1)) -> AST tipada para PHP 8.2+."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple

from lark import Lark, Token, Transformer, Tree

from .ast_nodes import (
    Arg,
    ArrayItem,
    ArrayLit,
    ArrowFunc,
    AssignExpr,
    ASTNode,
    BinOp,
    Block,
    BoolLit,
    BreakStmt,
    CallExpr,
    CatchClause,
    ClassDecl,
    ClosureExpr,
    ConstDecl,
    ContinueStmt,
    DeclareStmt,
    DoWhileStmt,
    EchoStmt,
    ElseIfBranch,
    EmptyStmt,
    Expr,
    ExprStmt,
    FloatLit,
    ForeachStmt,
    ForStmt,
    FuncDecl,
    GlobalDecl,
    IdRef,
    IfStmt,
    IncDecExpr,
    IndexAccess,
    InterpolatedString,
    IntLit,
    MatchArm,
    MatchExpr,
    MethodCall,
    MethodDecl,
    NewExpr,
    NullLit,
    Param,
    Program,
    PropAccess,
    PropDecl,
    ReturnStmt,
    StaticDecl,
    StringLit,
    SwitchCase,
    SwitchStmt,
    TernaryExpr,
    ThrowStmt,
    TryStmt,
    UnaryOp,
    UseVar,
    VarRef,
    WhileStmt,
    YieldStmt,
)

GRAMMAR_PATH = Path(__file__).resolve().parent / "gramatica.lark"

_PARSER_CACHE: Optional[Lark] = None
_LEXER_PARSER_CACHE: Optional[Lark] = None


def get_parser() -> Lark:
    """Retorna instância singleton do parser LALR(1) compilado a partir de gramatica.lark."""
    global _PARSER_CACHE
    if _PARSER_CACHE is None:
        grammar = GRAMMAR_PATH.read_text(encoding="utf-8")
        _PARSER_CACHE = Lark(grammar, parser="lalr", start=["start", "expr"])
    return _PARSER_CACHE


def _get_lexer_parser() -> Lark:
    """Retorna instância LALR(1) com keep_all_tokens=True para inspeção léxica completa."""
    global _LEXER_PARSER_CACHE
    if _LEXER_PARSER_CACHE is None:
        grammar = GRAMMAR_PATH.read_text(encoding="utf-8")
        _LEXER_PARSER_CACHE = Lark(grammar, parser="lalr", keep_all_tokens=True)
    return _LEXER_PARSER_CACHE


def lex_php(code: str) -> List[Token]:
    """Executa a análise léxica completa e retorna todos os tokens (incluindo palavras-chave e delimitadores)."""
    tokens: List[Token] = []
    tree = _get_lexer_parser().parse(code)
    _collect_tokens(tree, tokens)
    return tokens


def _collect_tokens(node: Any, out: List[Token]) -> None:
    if isinstance(node, Token):
        out.append(node)
    elif isinstance(node, Tree):
        for ch in node.children:
            _collect_tokens(ch, out)


def _unescape_sq_string(raw: str) -> str:
    """Decodifica string PHP de aspas simples ('...'): apenas \\' e \\\\ são escapes."""
    inner = raw[1:-1]
    out: List[str] = []
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if ch == "\\" and i + 1 < n and inner[i + 1] in ("'", "\\"):
            out.append(inner[i + 1])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_dq_string(raw: str, expr_parser: Lark, builder: "ASTBuilder") -> Expr:
    """Decodifica string PHP de aspas duplas (\"...\"), suportando escapes e interpolação {$expr}."""
    inner = raw[1:-1]
    parts: List[Any] = []
    buf: List[str] = []
    i = 0
    n = len(inner)

    def flush_buf() -> None:
        if buf:
            parts.append(StringLit("".join(buf)))
            buf.clear()

    escape_map = {
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "f": "\f",
        "\\": "\\",
        '"': '"',
        "$": "$",
    }

    while i < n:
        ch = inner[i]
        if ch == "\\" and i + 1 < n:
            nxt = inner[i + 1]
            if nxt in escape_map:
                buf.append(escape_map[nxt])
                i += 2
                continue
            buf.append("\\")
            buf.append(nxt)
            i += 2
            continue

        # Interpolação complexa {$expr}
        if ch == "{" and i + 1 < n and inner[i + 1] == "$":
            flush_buf()
            depth = 1
            j = i + 1
            in_sq = False
            while j < n and depth > 0:
                c = inner[j]
                if c == "'" and (j == 0 or inner[j - 1] != "\\"):
                    in_sq = not in_sq
                elif not in_sq:
                    if c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            break
                j += 1
            expr_src = inner[i + 1 : j]
            sub_tree = expr_parser.parse(expr_src, start="expr")
            expr_ast = builder.transform(sub_tree)
            parts.append(expr_ast)
            i = j + 1
            continue

        # Interpolação simples $identificador
        if ch == "$" and i + 1 < n and (inner[i + 1].isalpha() or inner[i + 1] == "_"):
            flush_buf()
            j = i + 1
            while j < n and (inner[j].isalnum() or inner[j] == "_"):
                j += 1
            var_name = inner[i + 1 : j]
            parts.append(VarRef(var_name))
            i = j
            continue

        buf.append(ch)
        i += 1

    flush_buf()

    if not parts:
        return StringLit("")
    if len(parts) == 1 and isinstance(parts[0], StringLit):
        return parts[0]
    return InterpolatedString(parts=parts)


class _FirstClassMarker:
    pass


class ASTBuilder(Transformer):
    """Converte a Parse Tree do Lark em nós AST tipados definidos em ast_nodes.py."""

    def __init__(self, parser: Lark) -> None:
        super().__init__()
        self._parser = parser

    @staticmethod
    def _clean_var(tok: Token) -> str:
        return str(tok).lstrip("$")

    # --- Programa ---
    def start(self, items: List[Any]) -> Program:
        stmts = [
            it
            for it in items
            if not isinstance(it, Token) and not isinstance(it, EmptyStmt)
        ]
        return Program(statements=stmts)

    # --- Comandos ---
    def declare_cmd(self, items: List[Any]) -> DeclareStmt:
        return DeclareStmt(directive=str(items[0]), value=items[1])

    def const_decl(self, items: List[Any]) -> ConstDecl:
        return ConstDecl(name=str(items[0]), value=items[1])

    def static_decl(self, items: List[Any]) -> StaticDecl:
        name = self._clean_var(items[0])
        init = items[1] if len(items) > 1 else None
        return StaticDecl(name=name, init=init)

    def global_decl(self, items: List[Any]) -> GlobalDecl:
        return GlobalDecl(names=[self._clean_var(t) for t in items])

    def echo_cmd(self, items: List[Any]) -> EchoStmt:
        return EchoStmt(exprs=list(items))

    def bloco(self, items: List[Any]) -> Block:
        stmts = [it for it in items if not isinstance(it, EmptyStmt)]
        return Block(statements=stmts)

    def if_cmd(self, items: List[Any]) -> IfStmt:
        cond = items[0]
        then_block = items[1]
        elseifs: List[ElseIfBranch] = []
        else_block: Optional[Block] = None
        for extra in items[2:]:
            if isinstance(extra, ElseIfBranch):
                elseifs.append(extra)
            elif isinstance(extra, Block):
                else_block = extra
        return IfStmt(
            condition=cond,
            then_block=then_block,
            elseif_branches=elseifs,
            else_block=else_block,
        )

    def elseif_part(self, items: List[Any]) -> ElseIfBranch:
        return ElseIfBranch(condition=items[0], body=items[1])

    def else_part(self, items: List[Any]) -> Block:
        return items[0]

    def switch_cmd(self, items: List[Any]) -> SwitchStmt:
        return SwitchStmt(subject=items[0], cases=list(items[1:]))

    def case_branch(self, items: List[Any]) -> SwitchCase:
        val = items[0]
        stmts = [s for s in items[1:] if not isinstance(s, EmptyStmt)]
        return SwitchCase(value=val, statements=stmts)

    def default_branch(self, items: List[Any]) -> SwitchCase:
        stmts = [s for s in items if not isinstance(s, EmptyStmt)]
        return SwitchCase(value=None, statements=stmts)

    def while_cmd(self, items: List[Any]) -> WhileStmt:
        return WhileStmt(condition=items[0], body=items[1])

    def do_while_cmd(self, items: List[Any]) -> DoWhileStmt:
        return DoWhileStmt(body=items[0], condition=items[1])

    def for_init(self, items: List[Any]) -> Optional[Expr]:
        return items[0] if items else None

    def for_cond(self, items: List[Any]) -> Optional[Expr]:
        return items[0] if items else None

    def for_update(self, items: List[Any]) -> Optional[Expr]:
        return items[0] if items else None

    def for_cmd(self, items: List[Any]) -> ForStmt:
        return ForStmt(init=items[0], condition=items[1], update=items[2], body=items[3])

    def foreach_cmd(self, items: List[Any]) -> ForeachStmt:
        iterable = items[0]
        key_var, val_var = items[1]
        body = items[2]
        return ForeachStmt(
            iterable=iterable, key_var=key_var, value_var=val_var, body=body
        )

    def foreach_kv(self, items: List[Any]) -> Tuple[Optional[str], str]:
        # items: [VAR, DOUBLE_ARROW, VAR]
        return (self._clean_var(items[0]), self._clean_var(items[2]))

    def foreach_val(self, items: List[Any]) -> Tuple[Optional[str], str]:
        return (None, self._clean_var(items[0]))

    def try_cmd(self, items: List[Any]) -> TryStmt:
        try_block = items[0]
        catches: List[CatchClause] = []
        finally_block: Optional[Block] = None
        for extra in items[1:]:
            if isinstance(extra, CatchClause):
                catches.append(extra)
            elif isinstance(extra, Block):
                finally_block = extra
        return TryStmt(
            try_block=try_block, catches=catches, finally_block=finally_block
        )

    def catch_clause(self, items: List[Any]) -> CatchClause:
        return CatchClause(
            exception_type=str(items[0]),
            var_name=self._clean_var(items[1]),
            body=items[2],
        )

    def finally_clause(self, items: List[Any]) -> Block:
        return items[0]

    def throw_cmd(self, items: List[Any]) -> ThrowStmt:
        return ThrowStmt(expr=items[0])

    def return_cmd(self, items: List[Any]) -> ReturnStmt:
        return ReturnStmt(value=items[0] if items else None)

    def yield_kv(self, items: List[Any]) -> YieldStmt:
        # items: [key_expr, DOUBLE_ARROW, val_expr]
        return YieldStmt(key=items[0], value=items[2])

    def yield_val(self, items: List[Any]) -> YieldStmt:
        return YieldStmt(key=None, value=items[0])

    def yield_empty(self, _items: List[Any]) -> YieldStmt:
        return YieldStmt(key=None, value=None)

    def break_cmd(self, _items: List[Any]) -> BreakStmt:
        return BreakStmt()

    def continue_cmd(self, _items: List[Any]) -> ContinueStmt:
        return ContinueStmt()

    def expr_stmt(self, items: List[Any]) -> ExprStmt:
        return ExprStmt(expr=items[0])

    def empty_stmt(self, _items: List[Any]) -> EmptyStmt:
        return EmptyStmt()

    # --- Funções e Classes ---
    def type_hint(self, items: List[Any]) -> str:
        return str(items[0])

    def return_type(self, items: List[Any]) -> str:
        return str(items[0])

    def param(self, items: List[Any]) -> Param:
        visibility: Optional[str] = None
        type_hint: Optional[str] = None
        by_ref = False
        name = ""
        default: Optional[Expr] = None

        for it in items:
            if isinstance(it, Token):
                if it.type == "VISIBILITY":
                    visibility = str(it)
                elif it.type == "AMP":
                    by_ref = True
                elif it.type == "VAR":
                    name = self._clean_var(it)
            elif isinstance(it, str):
                type_hint = it
            else:
                default = it

        return Param(
            name=name,
            type_hint=type_hint,
            by_ref=by_ref,
            default=default,
            visibility=visibility,
        )

    def param_list(self, items: List[Any]) -> List[Param]:
        return list(items)

    def func_decl(self, items: List[Any]) -> FuncDecl:
        name = str(items[0])
        params: List[Param] = []
        return_type: Optional[str] = None
        body: Optional[Block] = None

        for it in items[1:]:
            if isinstance(it, Token):
                continue
            if isinstance(it, list):
                params = it
            elif isinstance(it, str):
                return_type = it
            elif isinstance(it, Block):
                body = it

        assert body is not None
        return FuncDecl(name=name, params=params, return_type=return_type, body=body)

    def prop_decl(self, items: List[Any]) -> PropDecl:
        visibility = "public"
        type_hint: Optional[str] = None
        name = ""
        default: Optional[Expr] = None
        for it in items:
            if isinstance(it, Token):
                if it.type == "VISIBILITY":
                    visibility = str(it)
                elif it.type == "VAR":
                    name = self._clean_var(it)
            elif isinstance(it, str):
                type_hint = it
            else:
                default = it
        return PropDecl(
            visibility=visibility, name=name, type_hint=type_hint, default=default
        )

    def abstract_method(self, items: List[Any]) -> MethodDecl:
        visibility = "public"
        name = ""
        params: List[Param] = []
        return_type: Optional[str] = None
        for it in items:
            if isinstance(it, Token):
                if it.type == "VISIBILITY":
                    visibility = str(it)
                elif it.type == "ID":
                    name = str(it)
            elif isinstance(it, list):
                params = it
            elif isinstance(it, str):
                return_type = it
        return MethodDecl(
            name=name,
            params=params,
            return_type=return_type,
            body=None,
            visibility=visibility,
            is_abstract=True,
        )

    def method_decl(self, items: List[Any]) -> MethodDecl:
        visibility = "public"
        name = ""
        params: List[Param] = []
        return_type: Optional[str] = None
        body: Optional[Block] = None
        for it in items:
            if isinstance(it, Token):
                if it.type == "VISIBILITY":
                    visibility = str(it)
                elif it.type == "ID":
                    name = str(it)
            elif isinstance(it, list):
                params = it
            elif isinstance(it, str):
                return_type = it
            elif isinstance(it, Block):
                body = it
        return MethodDecl(
            name=name,
            params=params,
            return_type=return_type,
            body=body,
            visibility=visibility,
            is_abstract=False,
        )

    def class_decl(self, items: List[Any]) -> ClassDecl:
        is_abstract = False
        ids: List[str] = []
        props: List[PropDecl] = []
        methods: List[MethodDecl] = []

        for it in items:
            if isinstance(it, Token):
                if it.type == "ABSTRACT":
                    is_abstract = True
                elif it.type == "ID":
                    ids.append(str(it))
            elif isinstance(it, PropDecl):
                props.append(it)
            elif isinstance(it, MethodDecl):
                methods.append(it)

        name = ids[0]
        parent = ids[1] if len(ids) > 1 else None
        return ClassDecl(
            name=name,
            parent=parent,
            is_abstract=is_abstract,
            properties=props,
            methods=methods,
        )

    # --- Expressões ---
    def op_binaria(self, items: List[Any]) -> BinOp:
        return BinOp(op=str(items[1]), left=items[0], right=items[2])

    def assign_expr(self, items: List[Any]) -> AssignExpr:
        return AssignExpr(target=items[0], op=str(items[1]), value=items[2])

    def ternary_expr(self, items: List[Any]) -> TernaryExpr:
        return TernaryExpr(condition=items[0], then_expr=items[1], else_expr=items[2])

    def op_unaria(self, items: List[Any]) -> UnaryOp:
        return UnaryOp(op=str(items[0]), operand=items[1])

    def pre_inc_dec(self, items: List[Any]) -> IncDecExpr:
        return IncDecExpr(op=str(items[0]), operand=items[1], prefix=True)

    def post_inc_dec(self, items: List[Any]) -> IncDecExpr:
        return IncDecExpr(op=str(items[1]), operand=items[0], prefix=False)

    def prop_access(self, items: List[Any]) -> PropAccess:
        # items: [obj, ARROW, ID]
        return PropAccess(obj=items[0], prop=str(items[2]))

    def index_access(self, items: List[Any]) -> IndexAccess:
        return IndexAccess(target=items[0], index=items[1])

    def first_class_callable(self, _items: List[Any]) -> _FirstClassMarker:
        return _FirstClassMarker()

    def arg_list(self, items: List[Any]) -> List[Arg]:
        return list(items)

    def named_arg(self, items: List[Any]) -> Arg:
        key = str(items[0]).rstrip(":")
        return Arg(value=items[1], name=key)

    def pos_arg(self, items: List[Any]) -> Arg:
        return Arg(value=items[0], name=None)

    def call_expr(self, items: List[Any]) -> Expr:
        callee = items[0]
        raw_args = items[1] if len(items) > 1 else []
        is_fc = isinstance(raw_args, _FirstClassMarker)
        args = [] if is_fc else list(raw_args)

        if isinstance(callee, PropAccess) and not is_fc:
            return MethodCall(obj=callee.obj, method=callee.prop, args=args)
        return CallExpr(callee=callee, args=args, is_first_class=is_fc)

    # --- Literais e Primários ---
    def lit_int(self, items: List[Any]) -> IntLit:
        return IntLit(value=int(str(items[0])))

    def lit_float(self, items: List[Any]) -> FloatLit:
        raw = str(items[0])
        return FloatLit(value=float(raw), raw=raw)

    def lit_bool(self, items: List[Any]) -> BoolLit:
        return BoolLit(value=(str(items[0]).lower() == "true"))

    def lit_null(self, _items: List[Any]) -> NullLit:
        return NullLit()

    def lit_sq_string(self, items: List[Any]) -> StringLit:
        return StringLit(value=_unescape_sq_string(str(items[0])))

    def lit_dq_string(self, items: List[Any]) -> Expr:
        return _parse_dq_string(str(items[0]), self._parser, self)

    def var_ref(self, items: List[Any]) -> VarRef:
        return VarRef(name=self._clean_var(items[0]))

    def id_ref(self, items: List[Any]) -> IdRef:
        return IdRef(name=str(items[0]))

    # --- Arrays ---
    def array_lit(self, items: List[Any]) -> ArrayLit:
        return ArrayLit(items=items[0] if items else [])

    def array_items(self, items: List[Any]) -> List[ArrayItem]:
        return list(items)

    def array_kv(self, items: List[Any]) -> ArrayItem:
        # items: [key, DOUBLE_ARROW, val]
        return ArrayItem(key=items[0], value=items[2])

    def array_val(self, items: List[Any]) -> ArrayItem:
        return ArrayItem(key=None, value=items[0])

    # --- Match ---
    def match_expr(self, items: List[Any]) -> MatchExpr:
        subject = items[0]
        arms = items[1] if len(items) > 1 else []
        return MatchExpr(subject=subject, arms=arms)

    def match_arms(self, items: List[Any]) -> List[MatchArm]:
        return list(items)

    def match_conds(self, items: List[Any]) -> List[Expr]:
        return list(items)

    def match_case(self, items: List[Any]) -> MatchArm:
        # items: [conds, DOUBLE_ARROW, result]
        return MatchArm(conditions=items[0], result=items[2])

    def match_default(self, items: List[Any]) -> MatchArm:
        # items: [DOUBLE_ARROW, result]
        return MatchArm(conditions=None, result=items[1])

    # --- Arrow Functions & Closures ---
    def arrow_func(self, items: List[Any]) -> ArrowFunc:
        params: List[Param] = []
        return_type: Optional[str] = None
        # Último item é o corpo (expressão)
        body = items[-1]
        for it in items[:-1]:
            if isinstance(it, Token):
                continue
            if isinstance(it, list):
                params = it
            elif isinstance(it, str):
                return_type = it
        return ArrowFunc(params=params, return_type=return_type, body=body)

    def use_clause(self, items: List[Any]) -> List[UseVar]:
        return list(items)

    def use_ref(self, items: List[Any]) -> UseVar:
        # items: [AMP, VAR]
        return UseVar(name=self._clean_var(items[1]), by_ref=True)

    def use_val(self, items: List[Any]) -> UseVar:
        return UseVar(name=self._clean_var(items[0]), by_ref=False)

    def closure_expr(self, items: List[Any]) -> ClosureExpr:
        params: List[Param] = []
        uses: List[UseVar] = []
        return_type: Optional[str] = None
        body: Optional[Block] = None

        for it in items:
            if isinstance(it, Token):
                continue
            if isinstance(it, list):
                if it and isinstance(it[0], UseVar):
                    uses = it
                else:
                    params = it
            elif isinstance(it, str):
                return_type = it
            elif isinstance(it, Block):
                body = it

        assert body is not None
        return ClosureExpr(
            params=params, uses=uses, return_type=return_type, body=body
        )

    # --- Instanciação ---
    def new_expr(self, items: List[Any]) -> NewExpr:
        class_name = str(items[0])
        raw_args = items[1] if len(items) > 1 else []
        args = [] if isinstance(raw_args, _FirstClassMarker) else list(raw_args)
        return NewExpr(class_name=class_name, args=args)


def parse_php(code: str) -> Program:
    """Executa análise léxica + sintática e constrói a AST tipada do programa PHP."""
    parser = get_parser()
    tree = parser.parse(code, start="start")
    builder = ASTBuilder(parser)
    ast = builder.transform(tree)
    assert isinstance(ast, Program)
    return ast


def format_ast(node: Any, indent: int = 0) -> str:
    """Formata a AST em representação textual legível para inspeção (--ast)."""
    pad = "  " * indent
    if is_dataclass(node):
        cls_name = type(node).__name__
        f_list = fields(node)
        if not f_list:
            return f"{pad}{cls_name}()"
        lines = [f"{pad}{cls_name}("]
        for f in f_list:
            val = getattr(node, f.name)
            if is_dataclass(val):
                lines.append(f"{pad}  {f.name}=")
                lines.append(format_ast(val, indent + 2))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{pad}  {f.name}=[]")
                else:
                    lines.append(f"{pad}  {f.name}=[")
                    for el in val:
                        lines.append(format_ast(el, indent + 2))
                    lines.append(f"{pad}  ]")
            else:
                lines.append(f"{pad}  {f.name}={val!r}")
        lines.append(f"{pad})")
        return "\n".join(lines)
    return f"{pad}{node!r}"
