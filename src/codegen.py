"""Gerador de Código C++20 Idiomático a partir da AST e Informação Semântica."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Set

from .ast_nodes import (
    Arg,
    ArrayLit,
    ArrowFunc,
    AssignExpr,
    BinOp,
    Block,
    BoolLit,
    BreakStmt,
    CallExpr,
    ClassDecl,
    ClosureExpr,
    ConstDecl,
    ContinueStmt,
    DeclareStmt,
    DoWhileStmt,
    EchoStmt,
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
    MatchExpr,
    MethodCall,
    MethodDecl,
    NewExpr,
    NullLit,
    Param,
    Program,
    PropAccess,
    ReturnStmt,
    StaticDecl,
    Stmt,
    StringLit,
    SwitchStmt,
    TernaryExpr,
    ThrowStmt,
    TryStmt,
    UnaryOp,
    VarRef,
    WhileStmt,
    YieldStmt,
)
from .semantic import (
    ClassInfo,
    PhpType,
    ScopeInfo,
    SemanticInfo,
    T_ANY_CALLABLE,
    T_BOOL,
    T_DYNAMIC,
    T_FLOAT,
    T_INT,
    T_STRING,
    T_UNKNOWN,
    T_VOID,
)

RUNTIME_HEADER_PATH = Path(__file__).resolve().parent / "runtime" / "php_runtime.hpp"

BUILTIN_CPP_MAP: Dict[str, str] = {
    "gettype": "php_rt::gettype",
    "microtime": "php_rt::microtime",
    "is_numeric": "php_rt::is_numeric",
    "in_array": "php_rt::in_array",
    "preg_match": "php_rt::preg_match",
    "bin2hex": "php_rt::bin2hex",
    "base64_encode": "php_rt::base64_encode",
    "array_map": "php_rt::array_map",
    "implode": "php_rt::implode",
    "strtoupper": "php_rt::strtoupper",
    "strtolower": "php_rt::strtolower",
    "strlen": "php_rt::strlen",
    "count": "php_rt::count",
    "assert": "php_rt::php_assert",
    "var_dump": "php_rt::var_dump",
    "readline": "php_rt::readline",
}


def _escape_cpp_string(s: str) -> str:
    """Escapa uma string Python para literal C++ válido entre aspas duplas."""
    out: List[str] = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\0":
            out.append("\\0")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


class CppCodeGenerator:
    """Gera código C++20 estruturado e legível a partir da AST PHP e da tabela semântica."""

    def __init__(
        self,
        program: Program,
        sem: SemanticInfo,
        embed_runtime: bool = False,
    ) -> None:
        self.program = program
        self.sem = sem
        self.embed_runtime = embed_runtime
        self._finally_counter = 0

    def generate(self) -> str:
        sections: List[str] = []

        # Cabeçalho
        header_lines = [
            "// Código C++20 gerado automaticamente pelo Transpilador PHP 8.2+ -> C++20",
            "// Compiladores e Paradigmas de Programação (UERN 2026.2) — Grupo 8",
        ]
        if self.sem.strict_types:
            header_lines.append("// Diretiva de origem: declare(strict_types=1);")
        sections.append("\n".join(header_lines))

        if self.embed_runtime:
            sections.append(RUNTIME_HEADER_PATH.read_text(encoding="utf-8").strip())
        else:
            sections.append('#include "php_runtime.hpp"')

        # 1. Declarações de classes
        class_decls = [s for s in self.program.statements if isinstance(s, ClassDecl)]
        for cls in class_decls:
            sections.append(self._emit_class(cls))

        # 2. Constantes de compilação (const) no escopo global
        const_lines: List[str] = []
        for s in self.program.statements:
            if isinstance(s, ConstDecl):
                ctype = self.sem.constants.get(s.name, T_STRING).to_cpp()
                val_cpp = self._emit_expr(s.value, self.sem.main_scope, set())
                const_lines.append(f"const {ctype} {s.name} = {val_cpp};")
        if const_lines:
            sections.append("\n".join(const_lines))

        # 3. Variáveis globais promovidas (acessadas por 'global $var' dentro de funções)
        if self.sem.hoisted_globals:
            glob_lines: List[str] = []
            for gname in sorted(self.sem.hoisted_globals):
                gtype = self.sem.main_scope.var_types.get(gname, T_INT).to_cpp()
                glob_lines.append(f"{gtype} {gname}{{}};")
            sections.append("\n".join(glob_lines))

        # 4. Declarações de funções
        func_decls = [s for s in self.program.statements if isinstance(s, FuncDecl)]
        for fn in func_decls:
            sections.append(self._emit_func(fn))

        # 5. Função principal int main()
        main_stmts = [
            s
            for s in self.program.statements
            if not isinstance(s, (ClassDecl, FuncDecl, ConstDecl, DeclareStmt, EmptyStmt))
        ]
        main_declared: Set[str] = set(self.sem.hoisted_globals)
        main_body = self._emit_stmt_list(
            main_stmts,
            scope=self.sem.main_scope,
            declared=main_declared,
            boxed=set(self.sem.main_scope.boxed_ref_vars),
            indent=1,
            current_class=None,
        )
        main_lines = ["int main() {"]
        if main_body:
            main_lines.append(main_body)
        main_lines.append("    return 0;")
        main_lines.append("}")
        sections.append("\n".join(main_lines))

        return "\n\n".join(sections) + "\n"

    # ------------------------------------------------------------------
    # Classes e Métodos (POO)
    # ------------------------------------------------------------------
    def _emit_class(self, cls: ClassDecl) -> str:
        ci = self.sem.classes[cls.name.lower()]
        parent_clause = ""
        if ci.parent_canonical:
            parent_clause = f" : public {ci.parent_canonical}"

        lines = [f"class {cls.name}{parent_clause} {{"]

        # Caso especial: subclasse de Exception sem membros extras herda construtores
        if ci.is_exception and not cls.properties and not cls.methods:
            lines.append("public:")
            lines.append(f"    using {ci.parent_canonical}::{ci.parent_canonical.split('::')[-1]};")
            lines.append("};")
            return "\n".join(lines)

        # Propriedades promovidas do __construct + propriedades explícitas
        props_by_vis: Dict[str, List[str]] = {"public": [], "protected": [], "private": []}
        for p in cls.properties:
            ptype = ci.prop_types.get(p.name, T_DYNAMIC).to_cpp()
            if p.default is not None:
                dval = self._emit_expr(p.default, self.sem.main_scope, set())
                props_by_vis[p.visibility].append(f"    {ptype} {p.name} = {dval};")
            else:
                props_by_vis[p.visibility].append(f"    {ptype} {p.name}{{}};")

        ctor = next((m for m in cls.methods if m.name == "__construct"), None)
        if ctor:
            for p in ctor.params:
                if p.visibility is not None:
                    ptype = ci.prop_types.get(p.name, T_DYNAMIC).to_cpp()
                    props_by_vis[p.visibility].append(f"    {ptype} {p.name};")

        for vis in ("protected", "private"):
            if props_by_vis[vis]:
                lines.append(f"{vis}:")
                lines.extend(props_by_vis[vis])

        lines.append("public:")
        if props_by_vis["public"]:
            lines.extend(props_by_vis["public"])

        if cls.is_abstract or ci.parent_canonical:
            lines.append(f"    virtual ~{cls.name}() = default;")

        # Métodos
        for meth in cls.methods:
            lines.append(self._emit_method(cls, ci, meth))

        lines.append("};")
        return "\n".join(lines)

    def _emit_method(self, cls: ClassDecl, ci: ClassInfo, meth: MethodDecl) -> str:
        mscope = self.sem.method_scopes.get((cls.name.lower(), meth.name.lower()))

        # Construtor PHP __construct -> Construtor C++ ClassName(...)
        if meth.name == "__construct":
            param_strs: List[str] = []
            inits: List[str] = []
            declared: Set[str] = set()
            for p in meth.params:
                pt = mscope.param_types.get(p.name, T_DYNAMIC) if mscope else T_DYNAMIC
                ref = "&" if p.by_ref else ""
                pstr = f"{pt.to_cpp()}{ref} {p.name}"
                if p.default is not None:
                    pstr += f" = {self._emit_expr(p.default, mscope or self.sem.main_scope, set())}"
                param_strs.append(pstr)
                declared.add(p.name)
                if p.visibility is not None:
                    inits.append(f"{p.name}({p.name})")

            init_clause = f" : {', '.join(inits)}" if inits else ""
            sig = f"    {cls.name}({', '.join(param_strs)}){init_clause}"
            if meth.body and meth.body.statements:
                body_str = self._emit_stmt_list(
                    meth.body.statements,
                    scope=mscope or self.sem.main_scope,
                    declared=declared,
                    boxed=set(),
                    indent=2,
                    current_class=ci,
                )
                return f"{sig} {{\n{body_str}\n    }}"
            return f"{sig} {{}}"

        # Método abstrato -> virtual ... = 0;
        ret_type = ci.method_return_types.get(meth.name.lower(), T_VOID).to_cpp()
        param_strs = []
        declared = set()
        for p in meth.params:
            pt = mscope.param_types.get(p.name, T_DYNAMIC) if mscope else T_DYNAMIC
            ref = "&" if p.by_ref else ""
            pstr = f"{pt.to_cpp()}{ref} {p.name}"
            if p.default is not None:
                pstr += f" = {self._emit_expr(p.default, mscope or self.sem.main_scope, set())}"
            param_strs.append(pstr)
            declared.add(p.name)

        if meth.is_abstract or meth.body is None:
            return f"    virtual {ret_type} {meth.name}({', '.join(param_strs)}) = 0;"

        is_override = self._parent_has_method(ci, meth.name)
        prefix = "" if is_override else "virtual "
        suffix = " override" if is_override else ""
        body_str = self._emit_stmt_list(
            meth.body.statements,
            scope=mscope or self.sem.main_scope,
            declared=declared,
            boxed=set(mscope.boxed_ref_vars) if mscope else set(),
            indent=2,
            current_class=ci,
        )
        return f"    {prefix}{ret_type} {meth.name}({', '.join(param_strs)}){suffix} {{\n{body_str}\n    }}"

    def _parent_has_method(self, ci: ClassInfo, method_name: str) -> bool:
        cur = ci.parent_canonical
        while cur:
            pci = self.sem.classes.get(cur.lower())
            if not pci:
                break
            if method_name.lower() in pci.method_return_types:
                return True
            cur = pci.parent_canonical
        return False

    # ------------------------------------------------------------------
    # Funções
    # ------------------------------------------------------------------
    def _emit_func(self, fn: FuncDecl) -> str:
        fscope = self.sem.func_scopes[fn.name.lower()]
        ret_cpp = fscope.return_type.to_cpp()

        template_params: List[str] = []
        param_strs: List[str] = []
        declared: Set[str] = set(fscope.global_vars)

        for p in fn.params:
            pt = fscope.param_types.get(p.name, T_FLOAT)
            declared.add(p.name)
            if pt == T_ANY_CALLABLE:
                tname = f"Fn_{p.name}"
                template_params.append(f"typename {tname}")
                pstr = f"{tname} {p.name}"
            else:
                ref = "&" if p.by_ref else ""
                pstr = f"{pt.to_cpp()}{ref} {p.name}"
                if p.default is not None:
                    dval = self._emit_expr(p.default, fscope, set())
                    pstr += f" = {dval}"
            param_strs.append(pstr)

        lines: List[str] = []
        if template_params:
            lines.append(f"template <{', '.join(template_params)}>")
        lines.append(f"{ret_cpp} {fn.name}({', '.join(param_strs)}) {{")

        body_str = self._emit_stmt_list(
            fn.body.statements,
            scope=fscope,
            declared=declared,
            boxed=set(fscope.boxed_ref_vars),
            indent=1,
            current_class=None,
        )
        if body_str:
            lines.append(body_str)
        lines.append("}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Comandos
    # ------------------------------------------------------------------
    def _emit_stmt_list(
        self,
        stmts: List[Stmt],
        scope: ScopeInfo,
        declared: Set[str],
        boxed: Set[str],
        indent: int,
        current_class: Optional[ClassInfo],
    ) -> str:
        chunks: List[str] = []
        for s in stmts:
            code = self._emit_stmt(s, scope, declared, boxed, indent, current_class)
            if code:
                chunks.append(code)
        return "\n".join(chunks)

    def _emit_stmt(
        self,
        stmt: Stmt,
        scope: ScopeInfo,
        declared: Set[str],
        boxed: Set[str],
        indent: int,
        current_class: Optional[ClassInfo],
    ) -> str:
        pad = "    " * indent

        if isinstance(stmt, (DeclareStmt, EmptyStmt)):
            return ""

        if isinstance(stmt, ConstDecl):
            ctype = self.sem.constants.get(stmt.name, T_STRING).to_cpp()
            val = self._emit_expr(stmt.value, scope, boxed, current_class)
            return f"{pad}const {ctype} {stmt.name} = {val};"

        if isinstance(stmt, StaticDecl):
            stype = scope.static_vars.get(stmt.name, T_INT).to_cpp()
            declared.add(stmt.name)
            if stmt.init is not None:
                val = self._emit_expr(stmt.init, scope, boxed, current_class)
                return f"{pad}static {stype} {stmt.name} = {val};"
            return f"{pad}static {stype} {stmt.name}{{}};"

        if isinstance(stmt, GlobalDecl):
            for n in stmt.names:
                declared.add(n)
            return f"{pad}// global {', '.join(stmt.names)}"

        if isinstance(stmt, EchoStmt):
            parts: List[str] = []
            for ex in stmt.exprs:
                parts.extend(self._flatten_echo_expr(ex, scope, boxed, current_class))
            stream = " << ".join(parts)
            return f"{pad}std::cout << {stream};"

        if isinstance(stmt, ExprStmt):
            # define("NAME", expr) -> const T NAME = expr;
            if (
                isinstance(stmt.expr, CallExpr)
                and isinstance(stmt.expr.callee, IdRef)
                and stmt.expr.callee.name.lower() == "define"
                and len(stmt.expr.args) >= 2
                and isinstance(stmt.expr.args[0].value, StringLit)
            ):
                cname = stmt.expr.args[0].value.value
                ctype = self.sem.constants.get(cname, T_DYNAMIC).to_cpp()
                cval = self._emit_expr(stmt.expr.args[1].value, scope, boxed, current_class)
                return f"{pad}const {ctype} {cname} = {cval};"

            # Atribuição simples com possível declaração inicial da variável
            if (
                isinstance(stmt.expr, AssignExpr)
                and stmt.expr.op == "="
                and isinstance(stmt.expr.target, VarRef)
            ):
                vname = stmt.expr.target.name
                rhs_cpp = self._emit_expr(
                    stmt.expr.value,
                    scope,
                    boxed,
                    current_class,
                    expected_type=scope.var_types.get(vname),
                )
                if vname not in declared:
                    declared.add(vname)
                    vtype = scope.var_types.get(vname, T_FLOAT)
                    if vname in boxed:
                        return f"{pad}auto {vname} = std::make_shared<{vtype.to_cpp()}>({rhs_cpp});"
                    if vtype.kind in ("callable", "generator", "any_callable"):
                        return f"{pad}auto {vname} = {rhs_cpp};"
                    return f"{pad}{vtype.to_cpp()} {vname} = {rhs_cpp};"
                lhs = f"(*{vname})" if vname in boxed else vname
                return f"{pad}{lhs} = {rhs_cpp};"

            expr_cpp = self._emit_expr(stmt.expr, scope, boxed, current_class)
            return f"{pad}{expr_cpp};"

        if isinstance(stmt, ReturnStmt):
            if stmt.value is None:
                return f"{pad}return;"
            val_cpp = self._emit_expr(
                stmt.value, scope, boxed, current_class, expected_type=scope.return_type
            )
            return f"{pad}return {val_cpp};"

        if isinstance(stmt, YieldStmt):
            k_cpp = (
                self._emit_expr(stmt.key, scope, boxed, current_class)
                if stmt.key is not None
                else "0"
            )
            v_cpp = (
                self._emit_expr(stmt.value, scope, boxed, current_class)
                if stmt.value is not None
                else "php_rt::PhpVar{}"
            )
            return f"{pad}co_yield std::make_pair({k_cpp}, {v_cpp});"

        if isinstance(stmt, BreakStmt):
            return f"{pad}break;"

        if isinstance(stmt, ContinueStmt):
            return f"{pad}continue;"

        if isinstance(stmt, Block):
            inner = self._emit_stmt_list(
                stmt.statements, scope, declared, boxed, indent + 1, current_class
            )
            return f"{pad}{{\n{inner}\n{pad}}}"

        if isinstance(stmt, IfStmt):
            cond = self._emit_expr(stmt.condition, scope, boxed, current_class)
            body = self._emit_stmt_list(
                stmt.then_block.statements, scope, set(declared), boxed, indent + 1, current_class
            )
            out = f"{pad}if ({cond}) {{\n{body}\n{pad}}}"
            for eb in stmt.elseif_branches:
                econd = self._emit_expr(eb.condition, scope, boxed, current_class)
                ebody = self._emit_stmt_list(
                    eb.body.statements, scope, set(declared), boxed, indent + 1, current_class
                )
                out += f" else if ({econd}) {{\n{ebody}\n{pad}}}"
            if stmt.else_block:
                ebody = self._emit_stmt_list(
                    stmt.else_block.statements, scope, set(declared), boxed, indent + 1, current_class
                )
                out += f" else {{\n{ebody}\n{pad}}}"
            return out

        if isinstance(stmt, SwitchStmt):
            subj = self._emit_expr(stmt.subject, scope, boxed, current_class)
            lines = [f"{pad}switch ({subj}) {{"]
            for sc in stmt.cases:
                if sc.value is None:
                    lines.append(f"{pad}    default:")
                else:
                    cval = self._emit_expr(sc.value, scope, boxed, current_class)
                    lines.append(f"{pad}    case {cval}:")
                cbody = self._emit_stmt_list(
                    sc.statements, scope, set(declared), boxed, indent + 2, current_class
                )
                if cbody:
                    lines.append(cbody)
            lines.append(f"{pad}}}")
            return "\n".join(lines)

        if isinstance(stmt, WhileStmt):
            cond = self._emit_expr(stmt.condition, scope, boxed, current_class)
            body = self._emit_stmt_list(
                stmt.body.statements, scope, declared, boxed, indent + 1, current_class
            )
            return f"{pad}while ({cond}) {{\n{body}\n{pad}}}"

        if isinstance(stmt, DoWhileStmt):
            cond = self._emit_expr(stmt.condition, scope, boxed, current_class)
            body = self._emit_stmt_list(
                stmt.body.statements, scope, declared, boxed, indent + 1, current_class
            )
            return f"{pad}do {{\n{body}\n{pad}}} while ({cond});"

        if isinstance(stmt, ForStmt):
            loop_decl = set(declared)
            init_str = ""
            if stmt.init is not None:
                if (
                    isinstance(stmt.init, AssignExpr)
                    and stmt.init.op == "="
                    and isinstance(stmt.init.target, VarRef)
                    and stmt.init.target.name not in loop_decl
                ):
                    vname = stmt.init.target.name
                    loop_decl.add(vname)
                    vt = scope.var_types.get(vname, T_INT).to_cpp()
                    rhs = self._emit_expr(stmt.init.value, scope, boxed, current_class)
                    init_str = f"{vt} {vname} = {rhs}"
                else:
                    init_str = self._emit_expr(stmt.init, scope, boxed, current_class)
            cond_str = (
                self._emit_expr(stmt.condition, scope, boxed, current_class)
                if stmt.condition is not None
                else ""
            )
            upd_str = (
                self._emit_expr(stmt.update, scope, boxed, current_class)
                if stmt.update is not None
                else ""
            )
            body = self._emit_stmt_list(
                stmt.body.statements, scope, loop_decl, boxed, indent + 1, current_class
            )
            return f"{pad}for ({init_str}; {cond_str}; {upd_str}) {{\n{body}\n{pad}}}"

        if isinstance(stmt, ForeachStmt):
            it_cpp = self._emit_expr(stmt.iterable, scope, boxed, current_class)
            loop_decl = set(declared)
            loop_decl.add(stmt.value_var)
            if stmt.key_var:
                loop_decl.add(stmt.key_var)
                body = self._emit_stmt_list(
                    stmt.body.statements, scope, loop_decl, boxed, indent + 1, current_class
                )
                inner_pad = "    " * (indent + 1)
                return (
                    f"{pad}for (int {stmt.key_var} = 0; "
                    f"{stmt.key_var} < static_cast<int>({it_cpp}.size()); ++{stmt.key_var}) {{\n"
                    f"{inner_pad}const auto& {stmt.value_var} = {it_cpp}[{stmt.key_var}];\n"
                    f"{body}\n"
                    f"{pad}}}"
                )
            body = self._emit_stmt_list(
                stmt.body.statements, scope, loop_decl, boxed, indent + 1, current_class
            )
            return f"{pad}for (const auto& {stmt.value_var} : {it_cpp}) {{\n{body}\n{pad}}}"

        if isinstance(stmt, TryStmt):
            if stmt.finally_block is not None:
                self._finally_counter += 1
                fname = f"__finally_{self._finally_counter}"
                fin_body = self._emit_stmt_list(
                    stmt.finally_block.statements,
                    scope,
                    set(declared),
                    boxed,
                    indent + 2,
                    current_class,
                )
                try_core = self._emit_try_catch(stmt, scope, declared, boxed, indent + 1, current_class)
                return (
                    f"{pad}{{\n"
                    f"{pad}    php_rt::Finally {fname}([&]() {{\n"
                    f"{fin_body}\n"
                    f"{pad}    }});\n"
                    f"{try_core}\n"
                    f"{pad}}}"
                )
            return self._emit_try_catch(stmt, scope, declared, boxed, indent, current_class)

        if isinstance(stmt, ThrowStmt):
            ex_cpp = self._emit_expr(stmt.expr, scope, boxed, current_class)
            return f"{pad}throw {ex_cpp};"

        return ""

    def _emit_try_catch(
        self,
        stmt: TryStmt,
        scope: ScopeInfo,
        declared: Set[str],
        boxed: Set[str],
        indent: int,
        current_class: Optional[ClassInfo],
    ) -> str:
        pad = "    " * indent
        try_body = self._emit_stmt_list(
            stmt.try_block.statements, scope, set(declared), boxed, indent + 1, current_class
        )
        out = f"{pad}try {{\n{try_body}\n{pad}}}"
        for c in stmt.catches:
            cname = self.sem.resolve_class_name(c.exception_type)
            cdecl = set(declared)
            cdecl.add(c.var_name)
            cbody = self._emit_stmt_list(
                c.body.statements, scope, cdecl, boxed, indent + 1, current_class
            )
            out += f" catch (const {cname}& {c.var_name}) {{\n{cbody}\n{pad}}}"
        return out

    # ------------------------------------------------------------------
    # Auxiliares de Echo / Strings
    # ------------------------------------------------------------------
    def _flatten_echo_expr(
        self,
        expr: Expr,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo],
    ) -> List[str]:
        if isinstance(expr, BinOp) and expr.op == ".":
            return self._flatten_echo_expr(
                expr.left, scope, boxed, current_class
            ) + self._flatten_echo_expr(expr.right, scope, boxed, current_class)
        if isinstance(expr, InterpolatedString):
            parts: List[str] = []
            for p in expr.parts:
                if isinstance(p, StringLit):
                    parts.append(_escape_cpp_string(p.value))
                else:
                    parts.append(
                        f"php_rt::to_string({self._emit_expr(p, scope, boxed, current_class)})"
                    )
            return parts
        if isinstance(expr, StringLit):
            return [_escape_cpp_string(expr.value)]
        return [f"php_rt::to_string({self._emit_expr(expr, scope, boxed, current_class)})"]

    # ------------------------------------------------------------------
    # Expressões
    # ------------------------------------------------------------------
    def _emit_expr(
        self,
        expr: Expr,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo] = None,
        expected_type: Optional[PhpType] = None,
    ) -> str:
        if isinstance(expr, IntLit):
            return str(expr.value)
        if isinstance(expr, FloatLit):
            return expr.raw
        if isinstance(expr, BoolLit):
            return "true" if expr.value else "false"
        if isinstance(expr, NullLit):
            return "nullptr"
        if isinstance(expr, StringLit):
            return f"std::string({_escape_cpp_string(expr.value)})"
        if isinstance(expr, InterpolatedString):
            parts: List[str] = []
            for p in expr.parts:
                if isinstance(p, StringLit):
                    parts.append(f"std::string({_escape_cpp_string(p.value)})")
                else:
                    parts.append(
                        f"php_rt::to_string({self._emit_expr(p, scope, boxed, current_class)})"
                    )
            return "(" + " + ".join(parts) + ")"
        if isinstance(expr, VarRef):
            if expr.name == "this":
                return "this"
            if expr.name in boxed:
                return f"(*{expr.name})"
            return expr.name
        if isinstance(expr, IdRef):
            return expr.name
        if isinstance(expr, AssignExpr):
            lhs = self._emit_expr(expr.target, scope, boxed, current_class)
            rhs = self._emit_expr(expr.value, scope, boxed, current_class)
            if expr.op == ".=":
                return f"{lhs} += php_rt::to_string({rhs})"
            return f"{lhs} {expr.op} {rhs}"
        if isinstance(expr, UnaryOp):
            inner = self._emit_expr(expr.operand, scope, boxed, current_class)
            return f"({expr.op}{inner})"
        if isinstance(expr, IncDecExpr):
            inner = self._emit_expr(expr.operand, scope, boxed, current_class)
            return f"{expr.op}{inner}" if expr.prefix else f"{inner}{expr.op}"
        if isinstance(expr, BinOp):
            if expr.op == ".":
                l = self._emit_expr(expr.left, scope, boxed, current_class)
                r = self._emit_expr(expr.right, scope, boxed, current_class)
                return f"php_rt::concat({l}, {r})"
            l = self._emit_expr(expr.left, scope, boxed, current_class)
            r = self._emit_expr(expr.right, scope, boxed, current_class)
            op_map = {
                "and": "&&",
                "or": "||",
                "===": "==",
                "!==": "!=",
            }
            cpp_op = op_map.get(expr.op, expr.op)
            return f"({l} {cpp_op} {r})"
        if isinstance(expr, TernaryExpr):
            c = self._emit_expr(expr.condition, scope, boxed, current_class)
            t = self._emit_expr(expr.then_expr, scope, boxed, current_class)
            e = self._emit_expr(expr.else_expr, scope, boxed, current_class)
            return f"({c} ? {t} : {e})"
        if isinstance(expr, PropAccess):
            obj = self._emit_expr(expr.obj, scope, boxed, current_class)
            op = self._member_op(expr.obj, scope, current_class)
            return f"{obj}{op}{expr.prop}"
        if isinstance(expr, IndexAccess):
            tgt = self._emit_expr(expr.target, scope, boxed, current_class)
            idx = self._emit_expr(expr.index, scope, boxed, current_class)
            return f"{tgt}[{idx}]"
        if isinstance(expr, MethodCall):
            obj = self._emit_expr(expr.obj, scope, boxed, current_class)
            op = self._member_op(expr.obj, scope, current_class)
            args_cpp = ", ".join(
                self._emit_expr(a.value, scope, boxed, current_class) for a in expr.args
            )
            return f"{obj}{op}{expr.method}({args_cpp})"
        if isinstance(expr, CallExpr):
            return self._emit_call(expr, scope, boxed, current_class)
        if isinstance(expr, ArrayLit):
            elem_t = (
                expected_type.elem
                if expected_type and expected_type.kind == "array" and expected_type.elem
                else None
            )
            if elem_t is None:
                elem_t = self._infer_array_elem_type(expr, scope)
            elems = ", ".join(
                self._emit_expr(it.value, scope, boxed, current_class) for it in expr.items
            )
            return f"std::vector<{elem_t.to_cpp()}>{{{elems}}}"
        if isinstance(expr, NewExpr):
            cname = self.sem.resolve_class_name(expr.class_name)
            args_cpp = ", ".join(
                self._emit_expr(a.value, scope, boxed, current_class) for a in expr.args
            )
            if self.sem.is_exception_class(expr.class_name):
                return f"{cname}({args_cpp})"
            return f"std::make_shared<{cname}>({args_cpp})"
        if isinstance(expr, MatchExpr):
            return self._emit_match(expr, scope, boxed, current_class, expected_type)
        if isinstance(expr, ArrowFunc):
            return self._emit_arrow_func(expr, scope, boxed, current_class)
        if isinstance(expr, ClosureExpr):
            return self._emit_closure(expr, scope, boxed, current_class)
        return "0"

    def _member_op(
        self, obj: Expr, scope: ScopeInfo, current_class: Optional[ClassInfo]
    ) -> str:
        if isinstance(obj, VarRef):
            if obj.name == "this":
                return "->"
            vt = scope.var_types.get(obj.name, T_UNKNOWN)
            if vt.kind == "generator":
                return "."
            if vt.kind == "object" and vt.is_exception:
                return "."
        return "->"

    def _infer_array_elem_type(self, arr: ArrayLit, scope: ScopeInfo) -> PhpType:
        if not arr.items:
            return T_DYNAMIC
        first = arr.items[0].value
        if isinstance(first, IntLit):
            return T_INT
        if isinstance(first, FloatLit):
            return T_FLOAT
        if isinstance(first, (StringLit, InterpolatedString)):
            return T_STRING
        if isinstance(first, BoolLit):
            return T_BOOL
        if isinstance(first, NewExpr):
            cnames = [
                it.value.class_name
                for it in arr.items
                if isinstance(it.value, NewExpr)
            ]
            lca = self.sem.find_lca_class(cnames)
            if lca:
                return PhpType("object", class_name=lca, is_exception=self.sem.is_exception_class(lca))
        return T_DYNAMIC

    def _emit_call(
        self,
        expr: CallExpr,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo],
    ) -> str:
        if isinstance(expr.callee, IdRef):
            raw_name = expr.callee.name
            fkey = raw_name.lower()

            # First-class callable: foo(...) -> lambda genérico encaminhando args
            if expr.is_first_class:
                target = BUILTIN_CPP_MAP.get(fkey, self.sem.resolve_func_name(raw_name))
                return (
                    f"[](auto&&... __args) {{ return {target}("
                    f"std::forward<decltype(__args)>(__args)...); }}"
                )

            # Built-in PHP
            if fkey in BUILTIN_CPP_MAP:
                cpp_fn = BUILTIN_CPP_MAP[fkey]
                args_cpp = ", ".join(
                    self._emit_expr(a.value, scope, boxed, current_class) for a in expr.args
                )
                return f"{cpp_fn}({args_cpp})"

            # Função definida pelo usuário (case-insensitive + named arguments)
            fn_decl = self.sem.functions.get(fkey)
            target_name = self.sem.resolve_func_name(raw_name)
            if fn_decl:
                ordered_exprs = self.sem.resolve_call_args(fn_decl.params, expr.args)
                args_cpp = ", ".join(
                    self._emit_expr(e, scope, boxed, current_class) for e in ordered_exprs
                )
                return f"{target_name}({args_cpp})"

            args_cpp = ", ".join(
                self._emit_expr(a.value, scope, boxed, current_class) for a in expr.args
            )
            return f"{target_name}({args_cpp})"

        # Chamada indireta via variável/expressão callable ($estrategia($dado), $geradorTokens())
        callee_cpp = self._emit_expr(expr.callee, scope, boxed, current_class)
        args_cpp = ", ".join(
            self._emit_expr(a.value, scope, boxed, current_class) for a in expr.args
        )
        return f"{callee_cpp}({args_cpp})"

    def _emit_match(
        self,
        expr: MatchExpr,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo],
        expected_type: Optional[PhpType],
    ) -> str:
        ret_suffix = (
            f" -> {expected_type.to_cpp()}"
            if expected_type and expected_type not in (T_UNKNOWN, T_VOID)
            else ""
        )
        is_match_true = isinstance(expr.subject, BoolLit) and expr.subject.value is True

        lines = [f"[&](){ret_suffix} {{"]
        if not is_match_true:
            subj = self._emit_expr(expr.subject, scope, boxed, current_class)
            lines.append(f"        const auto& __match_val = {subj};")

        first_cond = True
        for arm in expr.arms:
            res_cpp = self._emit_expr(arm.result, scope, boxed, current_class)
            if arm.conditions is None:
                prefix = "else " if not first_cond else ""
                lines.append(f"        {prefix}return {res_cpp};")
            else:
                if is_match_true:
                    cond_exprs = [
                        self._emit_expr(c, scope, boxed, current_class) for c in arm.conditions
                    ]
                else:
                    cond_exprs = [
                        f"(__match_val == {self._emit_expr(c, scope, boxed, current_class)})"
                        for c in arm.conditions
                    ]
                cond_joined = " || ".join(cond_exprs)
                kw = "if" if first_cond else "else if"
                lines.append(f"        {kw} ({cond_joined}) return {res_cpp};")
                first_cond = False

        lines.append("    }()")
        return "\n".join(lines)

    def _emit_arrow_func(
        self,
        expr: ArrowFunc,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo],
    ) -> str:
        param_strs: List[str] = []
        for p in expr.params:
            pt = self._param_hint_to_cpp(p.type_hint)
            param_strs.append(f"{pt} {p.name}")
        ret_str = f" -> {self._param_hint_to_cpp(expr.return_type)}" if expr.return_type else ""
        body_cpp = self._emit_expr(expr.body, scope, boxed, current_class)
        return f"[=]({', '.join(param_strs)}){ret_str} {{ return {body_cpp}; }}"

    def _emit_closure(
        self,
        expr: ClosureExpr,
        scope: ScopeInfo,
        boxed: Set[str],
        current_class: Optional[ClassInfo],
    ) -> str:
        cscope = self.sem.closure_scopes.get(id(expr), ScopeInfo("closure"))
        captures: List[str] = []
        closure_boxed: Set[str] = set()
        declared: Set[str] = set()

        for u in expr.uses:
            captures.append(u.name)
            declared.add(u.name)
            if u.by_ref and u.name in boxed:
                closure_boxed.add(u.name)

        param_strs: List[str] = []
        for p in expr.params:
            pt = self._param_hint_to_cpp(p.type_hint)
            ref = "&" if p.by_ref else ""
            param_strs.append(f"{pt}{ref} {p.name}")
            declared.add(p.name)

        ret_str = (
            f" -> {cscope.return_type.to_cpp()}"
            if cscope.return_type != T_UNKNOWN
            else ""
        )
        body_str = self._emit_stmt_list(
            expr.body.statements,
            scope=cscope,
            declared=declared,
            boxed=closure_boxed,
            indent=2,
            current_class=current_class,
        )
        return f"[{', '.join(captures)}]({', '.join(param_strs)}){ret_str} {{\n{body_str}\n    }}"

    @staticmethod
    def _param_hint_to_cpp(hint: Optional[str]) -> str:
        if not hint:
            return "double"
        low = hint.lower()
        mapping = {
            "int": "int",
            "float": "double",
            "string": "std::string",
            "bool": "bool",
            "void": "void",
        }
        return mapping.get(low, hint)


def generate_cpp(
    program: Program, sem: SemanticInfo, embed_runtime: bool = False
) -> str:
    """Ponto de entrada da fase de Geração de Código C++20."""
    return CppCodeGenerator(program, sem, embed_runtime=embed_runtime).generate()
