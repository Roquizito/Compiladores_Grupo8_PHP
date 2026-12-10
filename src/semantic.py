"""Analisador Semântico — Tabela de Símbolos, Escopos, Inferência de Tipos e Análise de Escape."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, Union

from .ast_nodes import (
    Arg,
    ArrayLit,
    ArrowFunc,
    AssignExpr,
    BinOp,
    Block,
    BoolLit,
    CallExpr,
    ClassDecl,
    ClosureExpr,
    ConstDecl,
    DeclareStmt,
    DoWhileStmt,
    EchoStmt,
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


# ============================================================================
# Sistema de Tipos Semânticos (PHP -> C++20)
# ============================================================================
@dataclass(frozen=True)
class PhpType:
    kind: str  # int, float, string, bool, void, null, dynamic, unknown, array, object, callable, generator, any_callable
    elem: Optional["PhpType"] = None
    key: Optional["PhpType"] = None
    class_name: Optional[str] = None
    is_exception: bool = False
    param_types: Tuple["PhpType", ...] = ()
    return_type: Optional["PhpType"] = None

    def to_cpp(self) -> str:
        if self.kind == "int":
            return "int"
        if self.kind == "float":
            return "double"
        if self.kind == "string":
            return "std::string"
        if self.kind == "bool":
            return "bool"
        if self.kind == "void":
            return "void"
        if self.kind == "dynamic":
            return "php_rt::PhpVar"
        if self.kind == "array":
            inner = self.elem.to_cpp() if self.elem and self.elem.kind != "unknown" else "php_rt::PhpVar"
            return f"std::vector<{inner}>"
        if self.kind == "assoc_array":
            kt = self.key.to_cpp() if self.key and self.key.kind != "unknown" else "std::string"
            vt = self.elem.to_cpp() if self.elem and self.elem.kind != "unknown" else "php_rt::PhpVar"
            return f"php_rt::AssocArray<{kt}, {vt}>"
        if self.kind == "object":
            assert self.class_name is not None
            if self.is_exception:
                return self.class_name
            return f"std::shared_ptr<{self.class_name}>"
        if self.kind == "callable":
            ret = self.return_type.to_cpp() if self.return_type else "void"
            ps = ", ".join(p.to_cpp() for p in self.param_types)
            return f"std::function<{ret}({ps})>"
        if self.kind == "generator":
            kt = self.key.to_cpp() if self.key and self.key.kind != "unknown" else "int"
            vt = self.elem.to_cpp() if self.elem and self.elem.kind != "unknown" else "php_rt::PhpVar"
            return f"php_rt::Generator<{kt}, {vt}>"
        if self.kind == "any_callable":
            return "auto"
        return "double"


T_INT = PhpType("int")
T_FLOAT = PhpType("float")
T_STRING = PhpType("string")
T_BOOL = PhpType("bool")
T_VOID = PhpType("void")
T_NULL = PhpType("null")
T_DYNAMIC = PhpType("dynamic")
T_UNKNOWN = PhpType("unknown")
T_ANY_CALLABLE = PhpType("any_callable")


def make_array(elem: PhpType) -> PhpType:
    return PhpType("array", elem=elem)


def make_assoc_array(key: PhpType, elem: PhpType) -> PhpType:
    return PhpType("assoc_array", key=key, elem=elem)


def make_object(class_name: str, is_exception: bool = False) -> PhpType:
    return PhpType("object", class_name=class_name, is_exception=is_exception)


def make_callable(params: List[PhpType], ret: PhpType) -> PhpType:
    return PhpType("callable", param_types=tuple(params), return_type=ret)


def make_generator(key: PhpType, val: PhpType) -> PhpType:
    return PhpType("generator", key=key, elem=val)


# ============================================================================
# Estruturas de Informação Semântica por Escopo
# ============================================================================
@dataclass
class ScopeInfo:
    name: str
    var_types: Dict[str, PhpType] = field(default_factory=dict)
    dynamic_vars: Set[str] = field(default_factory=set)
    boxed_ref_vars: Set[str] = field(default_factory=set)
    static_vars: Dict[str, PhpType] = field(default_factory=dict)
    global_vars: Set[str] = field(default_factory=set)
    param_types: Dict[str, PhpType] = field(default_factory=dict)
    return_type: PhpType = T_VOID
    is_generator: bool = False
    has_auto_yield_key: bool = False
    yield_key_type: PhpType = T_INT
    yield_val_type: PhpType = T_UNKNOWN


@dataclass
class ClassInfo:
    decl: ClassDecl
    parent_canonical: Optional[str]
    is_exception: bool
    prop_types: Dict[str, PhpType] = field(default_factory=dict)
    method_return_types: Dict[str, PhpType] = field(default_factory=dict)


@dataclass
class SemanticInfo:
    strict_types: bool = False
    functions: Dict[str, FuncDecl] = field(default_factory=dict)  # lowercase -> FuncDecl
    func_canonical: Dict[str, str] = field(default_factory=dict)  # lowercase -> canonical
    func_scopes: Dict[str, ScopeInfo] = field(default_factory=dict)  # lowercase -> ScopeInfo
    classes: Dict[str, ClassInfo] = field(default_factory=dict)  # lowercase -> ClassInfo
    class_canonical: Dict[str, str] = field(default_factory=dict)
    method_scopes: Dict[Tuple[str, str], ScopeInfo] = field(default_factory=dict)
    closure_scopes: Dict[int, ScopeInfo] = field(default_factory=dict)  # id(ClosureExpr) -> ScopeInfo
    main_scope: ScopeInfo = field(default_factory=lambda: ScopeInfo("main"))
    hoisted_globals: Set[str] = field(default_factory=set)
    constants: Dict[str, PhpType] = field(default_factory=dict)

    def resolve_func_name(self, name: str) -> str:
        """Resolve nome de função PHP com insensibilidade à caixa."""
        return self.func_canonical.get(name.lower(), name)

    def resolve_class_name(self, name: str) -> str:
        if name.lower() == "exception":
            return "php_rt::Exception"
        return self.class_canonical.get(name.lower(), name)

    def is_exception_class(self, name: str) -> bool:
        if name.lower() == "exception":
            return True
        ci = self.classes.get(name.lower())
        return ci.is_exception if ci else False

    def find_method(self, class_name: str, method_name: str) -> Optional[MethodDecl]:
        """Localiza a declaração de método (ou __construct) na classe ou em suas superclasses."""
        cur: Optional[str] = self.resolve_class_name(class_name)
        target = method_name.lower()
        visited: Set[str] = set()
        while cur and cur.lower() not in visited:
            visited.add(cur.lower())
            ci = self.classes.get(cur.lower())
            if not ci:
                break
            for m in ci.decl.methods:
                if m.name.lower() == target:
                    return m
            cur = ci.parent_canonical
        return None

    def find_prop_type(self, class_name: str, prop_name: str) -> PhpType:
        """Localiza o tipo de uma propriedade na classe ou em suas superclasses."""
        cur: Optional[str] = self.resolve_class_name(class_name)
        visited: Set[str] = set()
        while cur and cur.lower() not in visited:
            visited.add(cur.lower())
            ci = self.classes.get(cur.lower())
            if not ci:
                break
            if prop_name in ci.prop_types:
                return ci.prop_types[prop_name]
            cur = ci.parent_canonical
        return T_DYNAMIC

    def find_lca_class(self, class_names: List[str]) -> Optional[str]:
        """Calcula o Ancestral Comum Mínimo (LCA) na hierarquia de herança única."""
        if not class_names:
            return None

        def chain(cname: str) -> List[str]:
            res: List[str] = []
            cur: Optional[str] = self.resolve_class_name(cname)
            visited: Set[str] = set()
            while cur and cur not in visited:
                visited.add(cur)
                res.append(cur)
                ci = self.classes.get(cur.lower())
                cur = ci.parent_canonical if ci else None
            return res

        chains = [chain(c) for c in class_names]
        common = set(chains[0])
        for ch in chains[1:]:
            common &= set(ch)
        for candidate in chains[0]:
            if candidate in common:
                return candidate
        return None

    def resolve_call_args(
        self, params: List[Param], args: List[Arg]
    ) -> List[Expr]:
        """Reordena argumentos nomeados e preenche parâmetros default em tempo de compilação."""
        has_named = any(a.name is not None for a in args)
        if not has_named:
            return [a.value for a in args]

        slots: List[Optional[Expr]] = [None] * len(params)
        name_to_idx = {p.name: idx for idx, p in enumerate(params)}

        pos_idx = 0
        for arg in args:
            if arg.name is None:
                if pos_idx < len(slots):
                    slots[pos_idx] = arg.value
                    pos_idx += 1
            else:
                if arg.name not in name_to_idx:
                    raise SemanticError(
                        f"Parâmetro nomeado desconhecido '{arg.name}'."
                    )
                slots[name_to_idx[arg.name]] = arg.value

        # Preencher defaults ausentes antes do último argumento fornecido
        last_filled = -1
        for i, val in enumerate(slots):
            if val is not None:
                last_filled = i

        result: List[Expr] = []
        for i in range(last_filled + 1):
            if slots[i] is not None:
                result.append(slots[i])  # type: ignore[arg-type]
            elif params[i].default is not None:
                result.append(params[i].default)  # type: ignore[arg-type]
            else:
                raise SemanticError(
                    f"Argumento obrigatório '${params[i].name}' não fornecido."
                )
        return result


class SemanticError(Exception):
    """Erro detectado durante a fase de Análise Semântica."""


# ============================================================================
# Analisador Semântico Principal
# ============================================================================
BUILTIN_RETURN_TYPES: Dict[str, PhpType] = {
    "gettype": T_STRING,
    "microtime": T_FLOAT,
    "is_numeric": T_BOOL,
    "in_array": T_BOOL,
    "preg_match": T_INT,
    "bin2hex": T_STRING,
    "base64_encode": T_STRING,
    "implode": T_STRING,
    "strtoupper": T_STRING,
    "strtolower": T_STRING,
    "strlen": T_INT,
    "count": T_INT,
    "abs": T_FLOAT,
    "assert": T_VOID,
    "var_dump": T_VOID,
    "define": T_VOID,
    "readline": T_DYNAMIC,
}


class SemanticAnalyzer:
    def __init__(self, program: Program) -> None:
        self.program = program
        self.info = SemanticInfo()
        self._call_arg_types: Dict[str, List[List[PhpType]]] = {}

    def analyze(self) -> SemanticInfo:
        # Passo 1: Registrar diretivas, classes e funções (suporte a forward refs e case-insensitivity)
        self._register_declarations()

        # Passo 2: Detectar variáveis globais referenciadas dentro de funções (hoisting)
        self._collect_hoisted_globals()

        # Passo 3: Pré-analisar tipos de argumentos em chamadas no escopo principal (para inferência de params untyped/array)
        self._analyze_main(first_pass=True)

        # Passo 4: Analisar todas as classes e métodos
        self._analyze_classes()

        # Passo 5: Analisar todas as funções
        self._analyze_functions()

        # Passo 6: Passagem final no escopo principal com tipos de retorno completos
        self._analyze_main(first_pass=False)

        return self.info

    # ------------------------------------------------------------------
    # Passo 1: Declarações
    # ------------------------------------------------------------------
    def _register_declarations(self) -> None:
        for stmt in self.program.statements:
            if isinstance(stmt, DeclareStmt):
                if stmt.directive.lower() == "strict_types" and isinstance(stmt.value, IntLit):
                    self.info.strict_types = bool(stmt.value.value)
            elif isinstance(stmt, ClassDecl):
                key = stmt.name.lower()
                self.info.class_canonical[key] = stmt.name
                self.info.classes[key] = ClassInfo(
                    decl=stmt,
                    parent_canonical=stmt.parent,
                    is_exception=False,
                )
            elif isinstance(stmt, FuncDecl):
                key = stmt.name.lower()
                self.info.functions[key] = stmt
                self.info.func_canonical[key] = stmt.name
                self.info.func_scopes[key] = ScopeInfo(name=stmt.name)

        # Resolver hierarquia de exceções e nomes canônicos de superclasses
        for key, ci in self.info.classes.items():
            if ci.decl.parent:
                ci.parent_canonical = self.info.resolve_class_name(ci.decl.parent)
            ci.is_exception = self._check_is_exception(ci.decl.name)

        # Registrar propriedades (explícitas e promovidas no __construct) e retornos de métodos
        for ci in self.info.classes.values():
            for prop in ci.decl.properties:
                ci.prop_types[prop.name] = self._hint_to_type(prop.type_hint)
            for meth in ci.decl.methods:
                if meth.name == "__construct":
                    for p in meth.params:
                        if p.visibility is not None:
                            ci.prop_types[p.name] = self._hint_to_type(p.type_hint)
                ci.method_return_types[meth.name.lower()] = self._hint_to_type(
                    meth.return_type
                )

    def _check_is_exception(self, class_name: str) -> bool:
        cur: Optional[str] = class_name
        visited: Set[str] = set()
        while cur and cur.lower() not in visited:
            visited.add(cur.lower())
            if cur.lower() in ("exception", "php_rt::exception"):
                return True
            ci = self.info.classes.get(cur.lower())
            if not ci or not ci.decl.parent:
                return False
            cur = ci.decl.parent
        return False

    def _hint_to_type(self, hint: Optional[str]) -> PhpType:
        if hint is None:
            return T_UNKNOWN
        low = hint.lower()
        if low == "int":
            return T_INT
        if low == "float":
            return T_FLOAT
        if low == "string":
            return T_STRING
        if low == "bool":
            return T_BOOL
        if low == "void":
            return T_VOID
        if low == "array":
            return make_array(T_UNKNOWN)
        if low == "callable":
            return T_ANY_CALLABLE
        if low == "closure":
            return make_callable([], T_UNKNOWN)
        if low == "generator":
            return make_generator(T_INT, T_UNKNOWN)
        if low in self.info.classes or low == "exception":
            canon = self.info.resolve_class_name(hint)
            return make_object(canon, is_exception=self.info.is_exception_class(hint))
        return T_DYNAMIC

    # ------------------------------------------------------------------
    # Passo 2: Hoisting de globais
    # ------------------------------------------------------------------
    def _collect_hoisted_globals(self) -> None:
        def walk_block(stmts: List[Stmt]) -> None:
            for s in stmts:
                if isinstance(s, GlobalDecl):
                    self.info.hoisted_globals.update(s.names)
                elif isinstance(s, Block):
                    walk_block(s.statements)
                elif isinstance(s, IfStmt):
                    walk_block(s.then_block.statements)
                    for eb in s.elseif_branches:
                        walk_block(eb.body.statements)
                    if s.else_block:
                        walk_block(s.else_block.statements)
                elif isinstance(s, (WhileStmt, DoWhileStmt, ForStmt, ForeachStmt)):
                    walk_block(s.body.statements)
                elif isinstance(s, TryStmt):
                    walk_block(s.try_block.statements)
                    for c in s.catches:
                        walk_block(c.body.statements)
                    if s.finally_block:
                        walk_block(s.finally_block.statements)
                elif isinstance(s, SwitchStmt):
                    for sc in s.cases:
                        walk_block(sc.statements)

        for fn in self.info.functions.values():
            walk_block(fn.body.statements)

    # ------------------------------------------------------------------
    # Passo 3 & 6: Escopo principal
    # ------------------------------------------------------------------
    def _analyze_main(self, first_pass: bool) -> None:
        scope = ScopeInfo("main")
        self.info.main_scope = scope
        assigned: Dict[str, List[PhpType]] = {}
        self._collect_boxed_refs(self.program.statements, scope)

        for stmt in self.program.statements:
            if isinstance(stmt, (FuncDecl, ClassDecl)):
                continue
            self._analyze_stmt(stmt, scope, assigned, current_class=None, record_calls=first_pass)

        self._finalize_scope_vars(scope, assigned)

    # ------------------------------------------------------------------
    # Passo 4: Classes e Métodos
    # ------------------------------------------------------------------
    def _analyze_classes(self) -> None:
        for ckey, ci in self.info.classes.items():
            for meth in ci.decl.methods:
                if meth.body is None:
                    continue
                scope = ScopeInfo(f"{ci.decl.name}::{meth.name}")
                assigned: Dict[str, List[PhpType]] = {}
                for p in meth.params:
                    pt = self._hint_to_type(p.type_hint)
                    if pt == T_UNKNOWN and p.default is not None:
                        pt = self._infer_expr(p.default, scope, current_class=ci)
                    if pt == T_UNKNOWN:
                        pt = T_FLOAT
                    scope.param_types[p.name] = pt
                    scope.var_types[p.name] = pt
                scope.return_type = self._hint_to_type(meth.return_type)
                self._collect_boxed_refs(meth.body.statements, scope)
                for s in meth.body.statements:
                    self._analyze_stmt(s, scope, assigned, current_class=ci)
                self._finalize_scope_vars(scope, assigned)
                self.info.method_scopes[(ckey, meth.name.lower())] = scope

    # ------------------------------------------------------------------
    # Passo 5: Funções
    # ------------------------------------------------------------------
    def _analyze_functions(self) -> None:
        for fkey, fn in self.info.functions.items():
            scope = ScopeInfo(fn.name)
            assigned: Dict[str, List[PhpType]] = {}
            call_samples = self._call_arg_types.get(fkey, [])

            for idx, p in enumerate(fn.params):
                pt = self._hint_to_type(p.type_hint)
                if pt.kind == "array" and pt.elem == T_UNKNOWN:
                    # Inferir tipo do elemento (ou array associativo) a partir dos call sites
                    for sample in call_samples:
                        if idx < len(sample) and sample[idx].kind in ("array", "assoc_array") and sample[idx].elem != T_UNKNOWN:
                            pt = sample[idx]
                            break
                    if pt.kind == "array" and pt.elem == T_UNKNOWN:
                        pt = make_array(T_STRING)
                elif pt == T_UNKNOWN:
                    if p.default is not None:
                        pt = self._infer_expr(p.default, scope, current_class=None)
                    else:
                        pt = T_FLOAT
                scope.param_types[p.name] = pt
                scope.var_types[p.name] = pt

            self._collect_boxed_refs(fn.body.statements, scope)

            # Verificar yields para identificar corrotina/gerador
            yields: List[YieldStmt] = []
            self._collect_yields(fn.body.statements, yields)
            if yields:
                scope.is_generator = True

            returns: List[PhpType] = []
            for s in fn.body.statements:
                self._analyze_stmt(s, scope, assigned, current_class=None, returns=returns)

            self._finalize_scope_vars(scope, assigned)

            if scope.is_generator:
                ktype = T_INT
                vtype = T_UNKNOWN
                for y in yields:
                    if y.key is None:
                        scope.has_auto_yield_key = True
                    else:
                        kt = self._infer_expr(y.key, scope, current_class=None)
                        if kt != T_UNKNOWN:
                            ktype = kt
                    if y.value is not None:
                        vt = self._infer_expr(y.value, scope, current_class=None)
                        if vt != T_UNKNOWN:
                            vtype = vt
                if vtype == T_UNKNOWN:
                    vtype = T_DYNAMIC
                scope.yield_key_type = ktype
                scope.yield_val_type = vtype
                scope.return_type = make_generator(ktype, vtype)
            else:
                hint_ret = self._hint_to_type(fn.return_type)
                if fn.return_type and fn.return_type.lower() == "closure" and returns:
                    scope.return_type = returns[0]
                elif hint_ret != T_UNKNOWN:
                    scope.return_type = hint_ret
                elif returns:
                    scope.return_type = self._merge_types(returns)
                else:
                    scope.return_type = T_VOID

            self.info.func_scopes[fkey] = scope

    # ------------------------------------------------------------------
    # Auxiliares de Escape Analysis (Closures) e Yields
    # ------------------------------------------------------------------
    def _collect_boxed_refs(self, stmts: List[Stmt], scope: ScopeInfo) -> None:
        """Identifica variáveis locais capturadas por referência (&) em closures que podem escapar."""
        def scan_expr(e: Optional[Expr]) -> None:
            if e is None:
                return
            if isinstance(e, ClosureExpr):
                for u in e.uses:
                    if u.by_ref:
                        scope.boxed_ref_vars.add(u.name)
            elif isinstance(e, AssignExpr):
                scan_expr(e.target)
                scan_expr(e.value)
            elif isinstance(e, BinOp):
                scan_expr(e.left)
                scan_expr(e.right)
            elif isinstance(e, (UnaryOp, IncDecExpr)):
                scan_expr(e.operand)
            elif isinstance(e, TernaryExpr):
                scan_expr(e.condition)
                scan_expr(e.then_expr)
                scan_expr(e.else_expr)
            elif isinstance(e, CallExpr):
                scan_expr(e.callee)
                for a in e.args:
                    scan_expr(a.value)
            elif isinstance(e, MethodCall):
                scan_expr(e.obj)
                for a in e.args:
                    scan_expr(a.value)
            elif isinstance(e, ArrayLit):
                for it in e.items:
                    scan_expr(it.key)
                    scan_expr(it.value)
            elif isinstance(e, MatchExpr):
                scan_expr(e.subject)
                for arm in e.arms:
                    if arm.conditions:
                        for c in arm.conditions:
                            scan_expr(c)
                    scan_expr(arm.result)
            elif isinstance(e, ArrowFunc):
                scan_expr(e.body)
            elif isinstance(e, NewExpr):
                for a in e.args:
                    scan_expr(a.value)
            elif isinstance(e, InterpolatedString):
                for p in e.parts:
                    scan_expr(p)

        def scan_stmts(sl: List[Stmt]) -> None:
            for s in sl:
                if isinstance(s, ReturnStmt):
                    scan_expr(s.value)
                elif isinstance(s, ExprStmt):
                    scan_expr(s.expr)
                elif isinstance(s, EchoStmt):
                    for ex in s.exprs:
                        scan_expr(ex)
                elif isinstance(s, IfStmt):
                    scan_expr(s.condition)
                    scan_stmts(s.then_block.statements)
                    for eb in s.elseif_branches:
                        scan_expr(eb.condition)
                        scan_stmts(eb.body.statements)
                    if s.else_block:
                        scan_stmts(s.else_block.statements)
                elif isinstance(s, (WhileStmt, DoWhileStmt, ForStmt, ForeachStmt)):
                    scan_stmts(s.body.statements)
                elif isinstance(s, TryStmt):
                    scan_stmts(s.try_block.statements)
                    for c in s.catches:
                        scan_stmts(c.body.statements)
                    if s.finally_block:
                        scan_stmts(s.finally_block.statements)

        scan_stmts(stmts)

    def _collect_yields(self, stmts: List[Stmt], out: List[YieldStmt]) -> None:
        for s in stmts:
            if isinstance(s, YieldStmt):
                out.append(s)
            elif isinstance(s, Block):
                self._collect_yields(s.statements, out)
            elif isinstance(s, IfStmt):
                self._collect_yields(s.then_block.statements, out)
                for eb in s.elseif_branches:
                    self._collect_yields(eb.body.statements, out)
                if s.else_block:
                    self._collect_yields(s.else_block.statements, out)
            elif isinstance(s, (WhileStmt, DoWhileStmt, ForStmt, ForeachStmt)):
                self._collect_yields(s.body.statements, out)
            elif isinstance(s, TryStmt):
                self._collect_yields(s.try_block.statements, out)
                for c in s.catches:
                    self._collect_yields(c.body.statements, out)
                if s.finally_block:
                    self._collect_yields(s.finally_block.statements, out)

    # ------------------------------------------------------------------
    # Análise de comandos e inferência de expressões
    # ------------------------------------------------------------------
    def _record_var_type(
        self, name: str, t: PhpType, scope: ScopeInfo, assigned: Dict[str, List[PhpType]]
    ) -> None:
        if t == T_UNKNOWN:
            return
        assigned.setdefault(name, []).append(t)
        if name not in scope.var_types:
            scope.var_types[name] = t
        else:
            merged = self._merge_types([scope.var_types[name], t])
            scope.var_types[name] = merged
            if merged == T_DYNAMIC:
                scope.dynamic_vars.add(name)

    def _finalize_scope_vars(
        self, scope: ScopeInfo, assigned: Dict[str, List[PhpType]]
    ) -> None:
        for name, tlist in assigned.items():
            merged = self._merge_types(tlist)
            scope.var_types[name] = merged
            if merged == T_DYNAMIC:
                scope.dynamic_vars.add(name)

    def _merge_types(self, types: List[PhpType]) -> PhpType:
        concrete = [t for t in types if t != T_UNKNOWN]
        if not concrete:
            return T_FLOAT
        first = concrete[0]
        if all(t == first for t in concrete):
            return first
        kinds = {t.kind for t in concrete}
        if kinds <= {"int", "float"}:
            return T_FLOAT
        if kinds == {"object"}:
            cnames = [t.class_name for t in concrete if t.class_name]
            lca = self.info.find_lca_class(cnames)
            if lca:
                return make_object(lca, is_exception=self.info.is_exception_class(lca))
        return T_DYNAMIC

    def _analyze_stmt(
        self,
        stmt: Stmt,
        scope: ScopeInfo,
        assigned: Dict[str, List[PhpType]],
        current_class: Optional[ClassInfo],
        returns: Optional[List[PhpType]] = None,
        record_calls: bool = False,
    ) -> None:
        if isinstance(stmt, ConstDecl):
            t = self._infer_expr(stmt.value, scope, current_class, record_calls=record_calls)
            self.info.constants[stmt.name] = t
        elif isinstance(stmt, StaticDecl):
            t = (
                self._infer_expr(stmt.init, scope, current_class, record_calls=record_calls)
                if stmt.init
                else T_INT
            )
            scope.static_vars[stmt.name] = t
            self._record_var_type(stmt.name, t, scope, assigned)
        elif isinstance(stmt, GlobalDecl):
            for n in stmt.names:
                scope.global_vars.add(n)
                if n in self.info.main_scope.var_types:
                    scope.var_types[n] = self.info.main_scope.var_types[n]
        elif isinstance(stmt, EchoStmt):
            for ex in stmt.exprs:
                self._infer_expr(ex, scope, current_class, record_calls=record_calls)
        elif isinstance(stmt, ExprStmt):
            # Tratar define("CONST", expr)
            if (
                isinstance(stmt.expr, CallExpr)
                and isinstance(stmt.expr.callee, IdRef)
                and stmt.expr.callee.name.lower() == "define"
                and len(stmt.expr.args) >= 2
                and isinstance(stmt.expr.args[0].value, StringLit)
            ):
                cname = stmt.expr.args[0].value.value
                ctype = self._infer_expr(
                    stmt.expr.args[1].value, scope, current_class, record_calls=record_calls
                )
                self.info.constants[cname] = ctype
            else:
                self._analyze_expr_effects(
                    stmt.expr, scope, assigned, current_class, record_calls=record_calls
                )
        elif isinstance(stmt, ReturnStmt):
            if stmt.value is not None:
                rt = self._infer_expr(
                    stmt.value, scope, current_class, record_calls=record_calls
                )
                if returns is not None:
                    returns.append(rt)
        elif isinstance(stmt, YieldStmt):
            if stmt.key is not None:
                self._infer_expr(stmt.key, scope, current_class, record_calls=record_calls)
            if stmt.value is not None:
                self._infer_expr(stmt.value, scope, current_class, record_calls=record_calls)
        elif isinstance(stmt, Block):
            for s in stmt.statements:
                self._analyze_stmt(s, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, IfStmt):
            self._infer_expr(stmt.condition, scope, current_class, record_calls=record_calls)
            self._analyze_stmt(stmt.then_block, scope, assigned, current_class, returns, record_calls)
            for eb in stmt.elseif_branches:
                self._infer_expr(eb.condition, scope, current_class, record_calls=record_calls)
                self._analyze_stmt(eb.body, scope, assigned, current_class, returns, record_calls)
            if stmt.else_block:
                self._analyze_stmt(stmt.else_block, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, SwitchStmt):
            self._infer_expr(stmt.subject, scope, current_class, record_calls=record_calls)
            for sc in stmt.cases:
                if sc.value is not None:
                    self._infer_expr(sc.value, scope, current_class, record_calls=record_calls)
                for s in sc.statements:
                    self._analyze_stmt(s, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, (WhileStmt, DoWhileStmt)):
            self._infer_expr(stmt.condition, scope, current_class, record_calls=record_calls)
            self._analyze_stmt(stmt.body, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, ForStmt):
            if stmt.init:
                self._analyze_expr_effects(stmt.init, scope, assigned, current_class, record_calls)
            if stmt.condition:
                self._infer_expr(stmt.condition, scope, current_class, record_calls=record_calls)
            if stmt.update:
                self._analyze_expr_effects(stmt.update, scope, assigned, current_class, record_calls)
            self._analyze_stmt(stmt.body, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, ForeachStmt):
            it_type = self._infer_expr(stmt.iterable, scope, current_class, record_calls=record_calls)
            if it_type.kind == "assoc_array":
                key_type = it_type.key or T_STRING
                elem_type = it_type.elem or T_DYNAMIC
            else:
                key_type = T_INT
                elem_type = it_type.elem if it_type.kind == "array" and it_type.elem else T_DYNAMIC
            if stmt.key_var:
                scope.var_types[stmt.key_var] = key_type
            scope.var_types[stmt.value_var] = elem_type
            self._analyze_stmt(stmt.body, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, TryStmt):
            self._analyze_stmt(stmt.try_block, scope, assigned, current_class, returns, record_calls)
            for c in stmt.catches:
                cname = self.info.resolve_class_name(c.exception_type)
                scope.var_types[c.var_name] = make_object(cname, is_exception=True)
                self._analyze_stmt(c.body, scope, assigned, current_class, returns, record_calls)
            if stmt.finally_block:
                self._analyze_stmt(stmt.finally_block, scope, assigned, current_class, returns, record_calls)
        elif isinstance(stmt, ThrowStmt):
            self._infer_expr(stmt.expr, scope, current_class, record_calls=record_calls)

    def _analyze_expr_effects(
        self,
        expr: Expr,
        scope: ScopeInfo,
        assigned: Dict[str, List[PhpType]],
        current_class: Optional[ClassInfo],
        record_calls: bool = False,
    ) -> PhpType:
        if isinstance(expr, AssignExpr):
            rhs_t = self._analyze_expr_effects(
                expr.value, scope, assigned, current_class, record_calls
            )
            if isinstance(expr.target, VarRef):
                if expr.op == "=":
                    self._record_var_type(expr.target.name, rhs_t, scope, assigned)
                elif expr.op == ".=":
                    self._record_var_type(expr.target.name, T_STRING, scope, assigned)
                else:
                    # +=, -=, etc. preservam tipo numérico existente
                    if expr.target.name not in scope.var_types:
                        self._record_var_type(expr.target.name, rhs_t, scope, assigned)
            return rhs_t
        return self._infer_expr(expr, scope, current_class, record_calls=record_calls)

    def _infer_expr(
        self,
        expr: Expr,
        scope: ScopeInfo,
        current_class: Optional[ClassInfo],
        record_calls: bool = False,
    ) -> PhpType:
        if isinstance(expr, IntLit):
            return T_INT
        if isinstance(expr, FloatLit):
            return T_FLOAT
        if isinstance(expr, BoolLit):
            return T_BOOL
        if isinstance(expr, NullLit):
            return T_NULL
        if isinstance(expr, (StringLit, InterpolatedString)):
            return T_STRING
        if isinstance(expr, VarRef):
            if expr.name == "this" and current_class:
                return make_object(current_class.decl.name)
            return scope.var_types.get(expr.name, T_UNKNOWN)
        if isinstance(expr, IdRef):
            if expr.name in self.info.constants:
                return self.info.constants[expr.name]
            return T_UNKNOWN
        if isinstance(expr, AssignExpr):
            return self._infer_expr(expr.value, scope, current_class, record_calls)
        if isinstance(expr, UnaryOp):
            if expr.op == "!":
                return T_BOOL
            return self._infer_expr(expr.operand, scope, current_class, record_calls)
        if isinstance(expr, IncDecExpr):
            return self._infer_expr(expr.operand, scope, current_class, record_calls)
        if isinstance(expr, BinOp):
            lt = self._infer_expr(expr.left, scope, current_class, record_calls)
            rt = self._infer_expr(expr.right, scope, current_class, record_calls)
            if expr.op == ".":
                return T_STRING
            if expr.op in ("==", "===", "!=", "!==", "<", "<=", ">", ">=", "&&", "||", "and", "or"):
                return T_BOOL
            if expr.op == "/":
                return T_FLOAT
            if lt == T_FLOAT or rt == T_FLOAT:
                return T_FLOAT
            if lt == T_INT and rt == T_INT:
                return T_INT
            return T_FLOAT
        if isinstance(expr, TernaryExpr):
            tt = self._infer_expr(expr.then_expr, scope, current_class, record_calls)
            et = self._infer_expr(expr.else_expr, scope, current_class, record_calls)
            return self._merge_types([tt, et])
        if isinstance(expr, ArrayLit):
            if not expr.items:
                return make_array(T_DYNAMIC)
            has_keys = any(it.key is not None for it in expr.items)
            elem_types = [
                self._infer_expr(it.value, scope, current_class, record_calls)
                for it in expr.items
            ]
            val_t = self._merge_types(elem_types)
            if has_keys:
                key_types = [
                    self._infer_expr(it.key, scope, current_class, record_calls)
                    if it.key is not None
                    else T_INT
                    for it in expr.items
                ]
                return make_assoc_array(self._merge_types(key_types), val_t)
            return make_array(val_t)
        if isinstance(expr, NewExpr):
            canon = self.info.resolve_class_name(expr.class_name)
            return make_object(canon, is_exception=self.info.is_exception_class(expr.class_name))
        if isinstance(expr, PropAccess):
            if isinstance(expr.obj, VarRef) and expr.obj.name == "this" and current_class:
                return self.info.find_prop_type(current_class.decl.name, expr.prop)
            obj_t = self._infer_expr(expr.obj, scope, current_class, record_calls)
            if obj_t.kind == "object" and obj_t.class_name:
                return self.info.find_prop_type(obj_t.class_name, expr.prop)
            return T_DYNAMIC
        if isinstance(expr, IndexAccess):
            tt = self._infer_expr(expr.target, scope, current_class, record_calls)
            if tt.kind in ("array", "assoc_array") and tt.elem:
                return tt.elem
            return T_DYNAMIC
        if isinstance(expr, MatchExpr):
            res_types = [
                self._infer_expr(arm.result, scope, current_class, record_calls)
                for arm in expr.arms
            ]
            return self._merge_types(res_types)
        if isinstance(expr, ArrowFunc):
            p_types = [
                self._hint_to_type(p.type_hint) if p.type_hint else T_FLOAT
                for p in expr.params
            ]
            ret_t = self._hint_to_type(expr.return_type)
            if ret_t == T_UNKNOWN:
                sub = ScopeInfo(f"{scope.name}::arrow", var_types=dict(scope.var_types))
                for p, pt in zip(expr.params, p_types):
                    sub.var_types[p.name] = pt
                ret_t = self._infer_expr(expr.body, sub, current_class)
            return make_callable(p_types, ret_t)
        if isinstance(expr, ClosureExpr):
            sub = ScopeInfo(f"{scope.name}::closure")
            for u in expr.uses:
                if u.name in scope.var_types:
                    sub.var_types[u.name] = scope.var_types[u.name]
            p_types = []
            for p in expr.params:
                pt = self._hint_to_type(p.type_hint) if p.type_hint else T_FLOAT
                p_types.append(pt)
                sub.var_types[p.name] = pt
            sub_assigned: Dict[str, List[PhpType]] = {}
            sub_returns: List[PhpType] = []
            for s in expr.body.statements:
                self._analyze_stmt(s, sub, sub_assigned, current_class, returns=sub_returns)
            self._finalize_scope_vars(sub, sub_assigned)
            ret_t = self._hint_to_type(expr.return_type)
            if ret_t == T_UNKNOWN and sub_returns:
                ret_t = self._merge_types(sub_returns)
            elif ret_t == T_UNKNOWN:
                ret_t = T_VOID
            sub.return_type = ret_t
            self.info.closure_scopes[id(expr)] = sub
            return make_callable(p_types, ret_t)
        if isinstance(expr, MethodCall):
            obj_t = self._infer_expr(expr.obj, scope, current_class, record_calls)
            if obj_t.kind == "generator":
                if expr.method == "valid":
                    return T_BOOL
                if expr.method == "key":
                    return obj_t.key or T_INT
                if expr.method == "current":
                    return obj_t.elem or T_DYNAMIC
                return T_VOID
            if obj_t.kind == "object" and obj_t.class_name:
                if expr.method.lower() == "getmessage" and obj_t.is_exception:
                    return T_STRING
                ci = self.info.classes.get(obj_t.class_name.lower())
                if ci and expr.method.lower() in ci.method_return_types:
                    return ci.method_return_types[expr.method.lower()]
            return T_DYNAMIC
        if isinstance(expr, CallExpr):
            arg_types = [
                self._infer_expr(a.value, scope, current_class, record_calls)
                for a in expr.args
            ]
            if isinstance(expr.callee, IdRef):
                fkey = expr.callee.name.lower()
                if record_calls and not expr.is_first_class:
                    self._call_arg_types.setdefault(fkey, []).append(arg_types)
                if expr.is_first_class:
                    fscope = self.info.func_scopes.get(fkey)
                    fn = self.info.functions.get(fkey)
                    if fn and fscope:
                        pts = [fscope.param_types.get(p.name, T_FLOAT) for p in fn.params]
                        return make_callable(pts, fscope.return_type)
                    return T_ANY_CALLABLE
                if fkey == "array_map" and len(arg_types) >= 2:
                    fn_t = arg_types[0]
                    if fn_t.kind == "callable" and fn_t.return_type:
                        return make_array(fn_t.return_type)
                    return arg_types[1]
                if fkey == "abs" and arg_types:
                    return T_INT if arg_types[0] == T_INT else T_FLOAT
                if fkey in BUILTIN_RETURN_TYPES:
                    return BUILTIN_RETURN_TYPES[fkey]
                if fkey in self.info.func_scopes:
                    return self.info.func_scopes[fkey].return_type
                if fkey in self.info.functions:
                    return self._hint_to_type(self.info.functions[fkey].return_type)
            elif isinstance(expr.callee, VarRef):
                vt = scope.var_types.get(expr.callee.name, T_UNKNOWN)
                if vt.kind == "callable" and vt.return_type:
                    return vt.return_type
            return T_UNKNOWN
        return T_UNKNOWN


def analyze_program(program: Program) -> SemanticInfo:
    """Ponto de entrada da fase de Análise Semântica."""
    return SemanticAnalyzer(program).analyze()
