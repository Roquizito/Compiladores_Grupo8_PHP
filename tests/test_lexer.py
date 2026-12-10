"""Testes unitários da fase de Análise Léxica (tokenização e prioridades)."""

import unittest
from lark.exceptions import LarkError

from src.parser import lex_php


class TestLexer(unittest.TestCase):
    def test_literais_tipos_dados(self) -> None:
        code = """<?php
        $a = 42;
        $b = 3.14;
        $c = true;
        $d = false;
        $e = null;
        $f = "texto duplo";
        $g = 'texto simples';
        """
        tokens = lex_php(code)
        by_type = [(t.type, t.value) for t in tokens]
        self.assertIn(("INT", "42"), by_type)
        self.assertIn(("FLOAT", "3.14"), by_type)
        self.assertIn(("BOOL", "true"), by_type)
        self.assertIn(("BOOL", "false"), by_type)
        self.assertIn(("NULL", "null"), by_type)
        self.assertIn(("DQ_STRING", '"texto duplo"'), by_type)
        self.assertIn(("SQ_STRING", "'texto simples'"), by_type)

    def test_operadores_e_simbolos_multicaractere(self) -> None:
        code = """<?php
        $x = 1 + 2 - 3 * 4 / 2 % 2;
        $x += 1;
        $x++;
        $y = ($x === 10) && ($x !== 0) || !false;
        $z = ($x <= 20 and $x >= 0) or ($x < 5);
        $s = "a" . "b";
        """
        tokens = lex_php(code)
        types = {t.type for t in tokens}
        for expected in (
            "OP_ADD",
            "OP_MUL",
            "OP_EQ",
            "OP_REL",
            "OP_AND",
            "OP_OR",
            "KW_AND",
            "KW_OR",
            "OP_UNARY",
            "OP_CONCAT",
            "INC_DEC",
            "ASSIGN_OP",
        ):
            self.assertIn(expected, types)

    def test_sensibilidade_caixa_variaveis_e_prefixos_de_keywords(self) -> None:
        code = """<?php
        $taxa = 1;
        $TAXA = 2;
        function ordenar($android, $trueValue, $falseFlag, $nullify) {
            return $android + $trueValue;
        }
        """
        tokens = lex_php(code)
        pairs = [(t.type, t.value) for t in tokens]
        self.assertIn(("VAR", "$taxa"), pairs)
        self.assertIn(("VAR", "$TAXA"), pairs)
        self.assertIn(("ID", "ordenar"), pairs)
        self.assertIn(("VAR", "$android"), pairs)
        self.assertIn(("VAR", "$trueValue"), pairs)
        self.assertIn(("VAR", "$falseFlag"), pairs)
        self.assertIn(("VAR", "$nullify"), pairs)

    def test_comentarios_ignorados(self) -> None:
        code = """<?php
        // comentario de linha
        # comentario estilo shell
        /**
         * Docblock multi-linha
         */
        $ok = 1; /* inline */
        """
        tokens = lex_php(code)
        values = [t.value for t in tokens]
        self.assertNotIn("// comentario de linha", values)
        self.assertIn("$ok", values)
        self.assertIn("1", values)

    def test_named_arg_vs_switch_default_e_ternario(self) -> None:
        code = """<?php
        function f($a, $b) { return $a ? $b : 0; }
        $r = f(b: 10, a: true);
        switch ($r) {
            case 10:
                break;
            default:
                break;
        }
        """
        tokens = lex_php(code)
        pairs = [(t.type, t.value) for t in tokens]
        self.assertIn(("NAMED_ARG_KEY", "b:"), pairs)
        self.assertIn(("NAMED_ARG_KEY", "a:"), pairs)
        self.assertIn(("DEFAULT", "default"), pairs)

    def test_erro_lexico_caractere_invalido(self) -> None:
        with self.assertRaises(LarkError):
            lex_php("<?php $x = @123;")

    def test_erro_lexico_string_nao_fechada(self) -> None:
        with self.assertRaises(LarkError):
            lex_php('<?php $s = "sem fechamento;')


if __name__ == "__main__":
    unittest.main()
