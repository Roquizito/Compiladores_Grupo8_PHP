"""Testes unitários da fase de Análise Sintática (LALR(1) e construção da AST)."""

import glob
import unittest
from pathlib import Path
from lark.exceptions import LarkError

from src.ast_nodes import (
    ArrowFunc,
    AssignExpr,
    BinOp,
    ClassDecl,
    ClosureExpr,
    DoWhileStmt,
    EchoStmt,
    ExprStmt,
    ForStmt,
    ForeachStmt,
    FuncDecl,
    IfStmt,
    IntLit,
    InterpolatedString,
    MatchExpr,
    MethodCall,
    Program,
    StringLit,
    SwitchStmt,
    TryStmt,
    VarRef,
    YieldStmt,
)
from src.parser import format_ast, parse_php


class TestParser(unittest.TestCase):
    def test_parse_todos_exemplos_origem_e_teste(self) -> None:
        files = ["src/teste.php"] + sorted(glob.glob("exemplos_origem/*.php"))
        self.assertEqual(len(files), 16)
        for fpath in files:
            with self.subTest(arquivo=fpath):
                code = Path(fpath).read_text(encoding="utf-8")
                ast = parse_php(code)
                self.assertIsInstance(ast, Program)
                self.assertGreater(len(ast.statements), 0)

    def test_precedencia_aritmetica_e_logica(self) -> None:
        ast = parse_php("<?php $x = 1 + 2 * 3; $y = true || false && false;")
        # $x = 1 + (2 * 3)
        stmt1 = ast.statements[0]
        self.assertIsInstance(stmt1, ExprStmt)
        assert isinstance(stmt1, ExprStmt)
        assign1 = stmt1.expr
        self.assertIsInstance(assign1, AssignExpr)
        assert isinstance(assign1, AssignExpr)
        add_op = assign1.value
        self.assertIsInstance(add_op, BinOp)
        assert isinstance(add_op, BinOp)
        self.assertEqual(add_op.op, "+")
        self.assertEqual(add_op.left, IntLit(1))
        self.assertIsInstance(add_op.right, BinOp)
        assert isinstance(add_op.right, BinOp)
        self.assertEqual(add_op.right.op, "*")

        # $y = true || (false && false)
        stmt2 = ast.statements[1]
        assert isinstance(stmt2, ExprStmt) and isinstance(stmt2.expr, AssignExpr)
        or_op = stmt2.expr.value
        assert isinstance(or_op, BinOp)
        self.assertEqual(or_op.op, "||")
        self.assertIsInstance(or_op.right, BinOp)
        assert isinstance(or_op.right, BinOp)
        self.assertEqual(or_op.right.op, "&&")

    def test_interpolacao_e_escapes_strings(self) -> None:
        ast = parse_php(
            r"""<?php
            echo "Valor de \$x: {$x}\n";
            echo '$x literal';
            echo "Método: {$obj->key()}";
            """
        )
        e1 = ast.statements[0]
        assert isinstance(e1, EchoStmt)
        interp1 = e1.exprs[0]
        self.assertIsInstance(interp1, InterpolatedString)
        assert isinstance(interp1, InterpolatedString)
        self.assertEqual(interp1.parts[0], StringLit("Valor de $x: "))
        self.assertEqual(interp1.parts[1], VarRef("x"))
        self.assertEqual(interp1.parts[2], StringLit("\n"))

        e2 = ast.statements[1]
        assert isinstance(e2, EchoStmt)
        self.assertEqual(e2.exprs[0], StringLit("$x literal"))

        e3 = ast.statements[2]
        assert isinstance(e3, EchoStmt)
        interp3 = e3.exprs[0]
        assert isinstance(interp3, InterpolatedString)
        self.assertIsInstance(interp3.parts[1], MethodCall)

    def test_estruturas_de_controle_completas(self) -> None:
        code = """<?php
        if ($a > 0) { echo 1; } elseif ($a == 0) { echo 0; } else { echo -1; }
        switch ($a) { case 1: echo "a"; break; default: echo "b"; }
        for ($i = 0; $i < 5; $i++) { echo $i; }
        for (; $i < 10; ) { $i++; }
        do { $i--; } while ($i > 0);
        foreach ($arr as $k => $v) { echo $v; }
        """
        ast = parse_php(code)
        self.assertIsInstance(ast.statements[0], IfStmt)
        self.assertIsInstance(ast.statements[1], SwitchStmt)
        self.assertIsInstance(ast.statements[2], ForStmt)
        for_empty = ast.statements[3]
        assert isinstance(for_empty, ForStmt)
        self.assertIsNone(for_empty.init)
        self.assertIsNotNone(for_empty.condition)
        self.assertIsNone(for_empty.update)
        self.assertIsInstance(ast.statements[4], DoWhileStmt)
        self.assertIsInstance(ast.statements[5], ForeachStmt)

    def test_paradigmas_avancados_ast(self) -> None:
        code = """<?php
        abstract class Base { abstract public function run(): void; }
        function gen(): Generator { yield 0 => "ok"; }
        $f = fn(int $x): int => $x * 2;
        $c = function() use (&$f): int { return 1; };
        $m = match (true) { $x > 0 => "pos", default => "zero" };
        try { throw new Exception("e"); } catch (Exception $e) {} finally {}
        """
        ast = parse_php(code)
        self.assertIsInstance(ast.statements[0], ClassDecl)
        fn = ast.statements[1]
        assert isinstance(fn, FuncDecl)
        self.assertIsInstance(fn.body.statements[0], YieldStmt)
        self.assertIsInstance(ast.statements[2].expr.value, ArrowFunc)  # type: ignore[attr-defined]
        self.assertIsInstance(ast.statements[3].expr.value, ClosureExpr)  # type: ignore[attr-defined]
        self.assertIsInstance(ast.statements[4].expr.value, MatchExpr)  # type: ignore[attr-defined]
        self.assertIsInstance(ast.statements[5], TryStmt)
        self.assertIn("Program(", format_ast(ast))

    def test_erros_sintaticos_rejeitados(self) -> None:
        invalid_samples = [
            "echo 1;",                  # Sem tag <?php
            "<?php $x = 1",             # Sem ponto e vírgula
            "<?php if ($x > 0 { }",     # Parêntese não fechado
            "<?php function ( ) {}",    # Declaração sem nome como stmt inválido
        ]
        for bad in invalid_samples:
            with self.subTest(codigo=bad):
                with self.assertRaises(LarkError):
                    parse_php(bad)


if __name__ == "__main__":
    unittest.main()
