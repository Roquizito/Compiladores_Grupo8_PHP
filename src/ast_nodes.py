"""Definição dos nós tipados da Árvore Sintática Abstrata (AST) para PHP 8.2+."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union


# --- Base ---
class ASTNode:
    pass


class Stmt(ASTNode):
    pass


class Expr(ASTNode):
    pass


# --- Programa ---
@dataclass
class Program(ASTNode):
    statements: List[Stmt]


# --- Comandos e Declarações ---
@dataclass
class DeclareStmt(Stmt):
    directive: str
    value: Expr


@dataclass
class ConstDecl(Stmt):
    name: str
    value: Expr


@dataclass
class StaticDecl(Stmt):
    name: str
    init: Optional[Expr] = None


@dataclass
class GlobalDecl(Stmt):
    names: List[str]


@dataclass
class EchoStmt(Stmt):
    exprs: List[Expr]


@dataclass
class Block(Stmt):
    statements: List[Stmt]


@dataclass
class ElseIfBranch(ASTNode):
    condition: Expr
    body: Block


@dataclass
class IfStmt(Stmt):
    condition: Expr
    then_block: Block
    elseif_branches: List[ElseIfBranch] = field(default_factory=list)
    else_block: Optional[Block] = None


@dataclass
class SwitchCase(ASTNode):
    value: Optional[Expr]  # None => default
    statements: List[Stmt]


@dataclass
class SwitchStmt(Stmt):
    subject: Expr
    cases: List[SwitchCase]


@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: Block


@dataclass
class DoWhileStmt(Stmt):
    body: Block
    condition: Expr


@dataclass
class ForStmt(Stmt):
    init: Optional[Expr]
    condition: Optional[Expr]
    update: Optional[Expr]
    body: Block


@dataclass
class ForeachStmt(Stmt):
    iterable: Expr
    key_var: Optional[str]
    value_var: str
    body: Block


@dataclass
class CatchClause(ASTNode):
    exception_type: str
    var_name: str
    body: Block


@dataclass
class TryStmt(Stmt):
    try_block: Block
    catches: List[CatchClause] = field(default_factory=list)
    finally_block: Optional[Block] = None


@dataclass
class ThrowStmt(Stmt):
    expr: Expr


@dataclass
class ReturnStmt(Stmt):
    value: Optional[Expr] = None


@dataclass
class YieldStmt(Stmt):
    key: Optional[Expr] = None
    value: Optional[Expr] = None


@dataclass
class BreakStmt(Stmt):
    pass


@dataclass
class ContinueStmt(Stmt):
    pass


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class EmptyStmt(Stmt):
    pass


# --- Funções e POO ---
@dataclass
class Param(ASTNode):
    name: str
    type_hint: Optional[str] = None
    by_ref: bool = False
    default: Optional[Expr] = None
    visibility: Optional[str] = None  # Constructor property promotion


@dataclass
class FuncDecl(Stmt):
    name: str
    params: List[Param]
    return_type: Optional[str]
    body: Block


@dataclass
class PropDecl(ASTNode):
    visibility: str
    name: str
    type_hint: Optional[str] = None
    default: Optional[Expr] = None


@dataclass
class MethodDecl(ASTNode):
    name: str
    params: List[Param]
    return_type: Optional[str]
    body: Optional[Block]  # None => abstract method
    visibility: str = "public"
    is_abstract: bool = False


@dataclass
class ClassDecl(Stmt):
    name: str
    parent: Optional[str]
    is_abstract: bool
    properties: List[PropDecl]
    methods: List[MethodDecl]


# --- Argumentos ---
@dataclass
class Arg(ASTNode):
    value: Expr
    name: Optional[str] = None  # Named argument if not None


# --- Expressões ---
@dataclass
class IntLit(Expr):
    value: int


@dataclass
class FloatLit(Expr):
    value: float
    raw: str


@dataclass
class BoolLit(Expr):
    value: bool


@dataclass
class NullLit(Expr):
    pass


@dataclass
class StringLit(Expr):
    value: str


@dataclass
class InterpolatedString(Expr):
    parts: List[Union[StringLit, Expr]]


@dataclass
class VarRef(Expr):
    name: str


@dataclass
class IdRef(Expr):
    name: str


@dataclass
class AssignExpr(Expr):
    target: Expr
    op: str
    value: Expr


@dataclass
class BinOp(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class UnaryOp(Expr):
    op: str
    operand: Expr


@dataclass
class IncDecExpr(Expr):
    op: str  # "++" or "--"
    operand: Expr
    prefix: bool


@dataclass
class TernaryExpr(Expr):
    condition: Expr
    then_expr: Expr
    else_expr: Expr


@dataclass
class CallExpr(Expr):
    callee: Expr
    args: List[Arg] = field(default_factory=list)
    is_first_class: bool = False


@dataclass
class MethodCall(Expr):
    obj: Expr
    method: str
    args: List[Arg] = field(default_factory=list)


@dataclass
class PropAccess(Expr):
    obj: Expr
    prop: str


@dataclass
class IndexAccess(Expr):
    target: Expr
    index: Expr


@dataclass
class ArrayItem(ASTNode):
    value: Expr
    key: Optional[Expr] = None


@dataclass
class ArrayLit(Expr):
    items: List[ArrayItem]


@dataclass
class MatchArm(ASTNode):
    conditions: Optional[List[Expr]]  # None => default
    result: Expr


@dataclass
class MatchExpr(Expr):
    subject: Expr
    arms: List[MatchArm]


@dataclass
class ArrowFunc(Expr):
    params: List[Param]
    return_type: Optional[str]
    body: Expr


@dataclass
class UseVar(ASTNode):
    name: str
    by_ref: bool = False


@dataclass
class ClosureExpr(Expr):
    params: List[Param]
    uses: List[UseVar]
    return_type: Optional[str]
    body: Block


@dataclass
class NewExpr(Expr):
    class_name: str
    args: List[Arg] = field(default_factory=list)
