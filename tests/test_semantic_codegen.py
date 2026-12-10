"""Testes unitários da fase de Análise Semântica e Geração de Código C++20."""

import unittest

from src.codegen import generate_cpp
from src.parser import parse_php
from src.semantic import SemanticError, analyze_program
from src.transpilador import transpilar_codigo


class TestSemanticAndCodegen(unittest.TestCase):
    def test_resolucao_case_insensitive_funcoes(self) -> None:
        code = """<?php
        function processarFaturamento(float $v): float { return $v * 2.0; }
        echo PROCESSARFATURAMENTO(10.0);
        """
        ast = parse_php(code)
        sem = analyze_program(ast)
        self.assertEqual(sem.resolve_func_name("PROCESSARFATURAMENTO"), "processarFaturamento")
        cpp = generate_cpp(ast, sem)
        self.assertIn("processarFaturamento(10.0)", cpp)
        self.assertNotIn("PROCESSARFATURAMENTO", cpp)

    def test_retipagem_dinamica_usa_phpvar(self) -> None:
        code = """<?php
        $x = 42;
        $x = "agora string";
        echo gettype($x);
        """
        ast = parse_php(code)
        sem = analyze_program(ast)
        self.assertIn("x", sem.main_scope.dynamic_vars)
        cpp = generate_cpp(ast, sem)
        self.assertIn("php_rt::PhpVar x = 42;", cpp)

    def test_hoisting_variavel_global(self) -> None:
        code = """<?php
        $g = 10;
        function inc(): int {
            global $g;
            $g += 5;
            return $g;
        }
        echo inc();
        """
        ast = parse_php(code)
        sem = analyze_program(ast)
        self.assertIn("g", sem.hoisted_globals)
        cpp = generate_cpp(ast, sem)
        self.assertIn("int g{};", cpp)

    def test_reordenacao_argumentos_nomeados_com_default(self) -> None:
        code = """<?php
        function cfg(string $a, int $b = 2, bool $c = true): string { return $a; }
        echo cfg(c: false, a: "x.php");
        """
        cpp = transpilar_codigo(code)
        # Deve preencher $b = 2 automaticamente na posição intermediária!
        self.assertIn('cfg(std::string("x.php"), 2, false)', cpp)

    def test_argumento_nomeado_desconhecido_gera_erro_semantico(self) -> None:
        code = """<?php
        function cfg(string $a): string { return $a; }
        echo cfg(inexistente: "x");
        """
        with self.assertRaises(SemanticError):
            transpilar_codigo(code)

    def test_escape_analysis_closure_captura_referencia(self) -> None:
        code = """<?php
        function makeCounter(): Closure {
            $n = 0;
            return function() use (&$n): int {
                $n++;
                return $n;
            };
        }
        """
        ast = parse_php(code)
        sem = analyze_program(ast)
        self.assertIn("n", sem.func_scopes["makecounter"].boxed_ref_vars)
        cpp = generate_cpp(ast, sem)
        self.assertIn("std::make_shared<int>(0)", cpp)
        self.assertIn("(*n)++", cpp)

    def test_lca_heranca_array_polimorfico(self) -> None:
        code = """<?php
        abstract class Forma { abstract public function area(): float; }
        class Circulo extends Forma { public function area(): float { return 3.14; } }
        class Quadrado extends Forma { public function area(): float { return 4.0; } }
        $formas = [new Circulo(), new Quadrado()];
        """
        ast = parse_php(code)
        sem = analyze_program(ast)
        self.assertEqual(sem.find_lca_class(["Circulo", "Quadrado"]), "Forma")
        cpp = generate_cpp(ast, sem)
        self.assertIn("std::vector<std::shared_ptr<Forma>> formas", cpp)

    def test_corrotina_gera_co_yield_e_generator(self) -> None:
        code = """<?php
        function gen(array $xs): Generator {
            foreach ($xs as $k => $v) {
                yield $k => strtoupper($v);
            }
        }
        $g = gen(["a", "b"]);
        """
        cpp = transpilar_codigo(code)
        self.assertIn("php_rt::Generator<int, std::string> gen(", cpp)
        self.assertIn("co_yield std::make_pair(k, php_rt::strtoupper(v));", cpp)

    def test_embed_runtime_embute_header(self) -> None:
        cpp = transpilar_codigo('<?php echo "ok";', embed_runtime=True)
        self.assertIn("namespace php_rt", cpp)
        self.assertNotIn('#include "php_runtime.hpp"', cpp)


if __name__ == "__main__":
    unittest.main()
