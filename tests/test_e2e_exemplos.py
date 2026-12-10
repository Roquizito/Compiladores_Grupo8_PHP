"""Testes de Integração End-to-End (PHP -> C++20 -> g++ -> Execução vs PHP 8.3).

Valida a corretude da transpilação executando todos os 15 programas canônicos
de `exemplos_origem/`, o script `src/teste.php` (com entrada padrão via stdin)
e programas extras cobrindo todas as estruturas exigidas na avaliação.
"""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.transpilador import compilar_cpp, transpilar

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXEMPLOS_DIR = PROJECT_ROOT / "exemplos_origem"


class TestEndToEndTranspilacao(unittest.TestCase):
    def _executar_e_comparar(
        self,
        php_path: Path,
        stdin_text: str = "",
        timestamp_line_index: int | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cpp_path = tmp_dir / f"{php_path.stem}.cpp"
            bin_path = tmp_dir / f"{php_path.stem}.out"

            transpilar(php_path, cpp_path)
            compilar_cpp(cpp_path, bin_path)

            cpp_proc = subprocess.run(
                [str(bin_path)],
                input=stdin_text,
                capture_output=True,
                text=True,
                check=True,
            )
            php_proc = subprocess.run(
                ["php", "-d", "zend.assertions=1", "-d", "assert.exception=1", str(php_path)],
                input=stdin_text,
                capture_output=True,
                text=True,
                check=True,
            )

            if timestamp_line_index is not None:
                c_lines = cpp_proc.stdout.splitlines()
                p_lines = php_proc.stdout.splitlines()
                self.assertEqual(len(c_lines), len(p_lines))
                for idx, (cl, pl) in enumerate(zip(c_lines, p_lines)):
                    if idx == timestamp_line_index:
                        self.assertRegex(
                            cl,
                            r"^\[04\] Constante de runtime: \d+(?:\.\d+)?$",
                        )
                    else:
                        self.assertEqual(cl, pl)
            else:
                self.assertEqual(
                    cpp_proc.stdout,
                    php_proc.stdout,
                    msg=f"Divergência de saída em {php_path.name}",
                )

    def _executar_snippet_e_comparar(
        self, php_code: str, stdin_text: str = "", embed_runtime: bool = False
    ) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            php_path = tmp_dir / "snippet.php"
            cpp_path = tmp_dir / "snippet.cpp"
            bin_path = tmp_dir / "snippet.out"
            php_path.write_text(php_code, encoding="utf-8")

            transpilar(php_path, cpp_path, embed_runtime=embed_runtime)
            if embed_runtime:
                res = subprocess.run(
                    ["g++", "-std=c++20", "-O2", str(cpp_path), "-o", str(bin_path)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, msg=res.stderr)
            else:
                compilar_cpp(cpp_path, bin_path)

            cpp_proc = subprocess.run(
                [str(bin_path)],
                input=stdin_text,
                capture_output=True,
                text=True,
                check=True,
            )
            php_proc = subprocess.run(
                ["php", "-d", "zend.assertions=1", "-d", "assert.exception=1", str(php_path)],
                input=stdin_text,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(cpp_proc.stdout, php_proc.stdout)
            return cpp_proc.stdout

    # --- Os 15 exemplos canônicos da 1ª unidade ---
    def test_01_nomes_identificadores(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "01_nomes_identificadores.php")

    def test_02_vinculacao_tipagem(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "02_vinculacao_tipagem.php")

    def test_03_escopo_tempo_vida(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "03_escopo_tempo_vida.php")

    def test_04_constantes_imutabilidade(self) -> None:
        self._executar_e_comparar(
            EXEMPLOS_DIR / "04_constantes_imutabilidade.php",
            timestamp_line_index=1,
        )

    def test_05_expressoes_efeitos_colaterais(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "05_expressoes_efeitos_colaterais.php")

    def test_06_comandos_protegidos(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "06_comandos_protegidos.php")

    def test_07_subprogramas_perfil(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "07_subprogramas_perfil.php")

    def test_08_passagem_parametros(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "08_passagem_parametros.php")

    def test_09_funcoes_delegadas(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "09_funcoes_delegadas.php")

    def test_10_funcoes_lambda_arrow(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "10_funcoes_lambda_arrow.php")

    def test_11_closures_escopo_lexico(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "11_closures_escopo_lexico.php")

    def test_12_corrotinas_geradores(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "12_corrotinas_geradores.php")

    def test_13_heranca_polimorfismo(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "13_heranca_polimorfismo.php")

    def test_14_tratamento_excecoes(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "14_tratamento_excecoes.php")

    def test_15_assercoes_defensivas(self) -> None:
        self._executar_e_comparar(EXEMPLOS_DIR / "15_assercoes_defensivas.php")

    # --- Script de validação com entrada padrão (readline) ---
    def test_src_teste_php_aprovado(self) -> None:
        self._executar_e_comparar(PROJECT_ROOT / "src" / "teste.php", stdin_text="8\n6\n")

    def test_src_teste_php_recuperacao(self) -> None:
        self._executar_e_comparar(PROJECT_ROOT / "src" / "teste.php", stdin_text="5\n4\n")

    # --- Testes extras de abrangência da 3ª avaliação ---
    def test_extra_expressoes_aritmeticas_e_logicas(self) -> None:
        code = """<?php
        $a = 20;
        $b = 4;
        echo "soma=" . ($a + $b) . "\\n";
        echo "sub=" . ($a - $b) . "\\n";
        echo "mul=" . ($a * $b) . "\\n";
        echo "div=" . ($a / $b) . "\\n";
        echo "mod=" . (23 % 5) . "\\n";
        if (($a > 10 && $b < 10) || !true) {
            echo "logica1=OK\\n";
        }
        if (($a == 20 and !false) or false) {
            echo "logica2=OK\\n";
        }
        """
        self._executar_snippet_e_comparar(code)

    def test_extra_for_dowhile_switch_elseif(self) -> None:
        code = """<?php
        $soma = 0;
        for ($i = 1; $i <= 5; $i++) {
            if ($i == 3) {
                continue;
            }
            $soma += $i;
        }
        echo "for_soma=" . $soma . "\\n";

        $n = 3;
        do {
            echo "do=" . $n . "\\n";
            $n--;
        } while ($n > 0);

        $op = 2;
        switch ($op) {
            case 1:
                echo "um\\n";
                break;
            case 2:
                echo "dois\\n";
                break;
            default:
                echo "outro\\n";
        }

        $nota = 6;
        if ($nota >= 7) {
            echo "A\\n";
        } elseif ($nota >= 5) {
            echo "B\\n";
        } else {
            echo "C\\n";
        }
        """
        self._executar_snippet_e_comparar(code)

    def test_extra_asseracao_falha_aborta_execucao(self) -> None:
        code = """<?php
        assert(1 > 2, "Invariante violada");
        echo "nao deve chegar aqui";
        """
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            php_path = tmp_dir / "fail_assert.php"
            cpp_path = tmp_dir / "fail_assert.cpp"
            bin_path = tmp_dir / "fail_assert.out"
            php_path.write_text(code, encoding="utf-8")

            transpilar(php_path, cpp_path)
            compilar_cpp(cpp_path, bin_path)
            res = subprocess.run([str(bin_path)], capture_output=True, text=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Invariante violada", res.stderr)

    def test_extra_cpp_autossuficiente_embed_runtime(self) -> None:
        code = """<?php
        function dobro(int $x): int { return $x * 2; }
        echo "dobro=" . dobro(21) . "\\n";
        """
        out = self._executar_snippet_e_comparar(code, embed_runtime=True)
        self.assertEqual(out, "dobro=42\n")

    def test_extra_divisao_float_e_phpvar_misto_e_abs(self) -> None:
        code = """<?php
        $a = 5;
        $b = 2;
        echo "div=" . ($a / $b) . "\\n";
        $x = readline();
        echo "soma=" . ($x + 1) . ",sub=" . (10 - $x) . ",eq=" . ($x == 5 ? "sim" : "nao") . "\\n";
        echo "abs=" . abs(-5) . "," . abs(-3.5) . "\\n";
        """
        self._executar_snippet_e_comparar(code, stdin_text="5\n")

    def test_extra_escopo_if_else_e_switch_string(self) -> None:
        code = """<?php
        $flag = true;
        if ($flag) {
            $res = 10;
        } else {
            $res = 20;
        }
        echo "res=" . $res . "\\n";

        $cmd = "run";
        switch ($cmd) {
            case "start":
            case "run":
                echo "executando\\n";
                break;
            default:
                echo "desconhecido\\n";
        }
        """
        self._executar_snippet_e_comparar(code)

    def test_extra_array_associativo_named_args_poo_e_yield_auto_key(self) -> None:
        code = """<?php
        $mapa = ["a" => 1, "b" => 2];
        $mapa["c"] = 3;
        foreach ($mapa as $k => $v) {
            echo $k . "=" . $v . ";";
        }
        echo "n=" . count($mapa) . "\\n";

        class Ponto {
            public function __construct(public int $x, public int $y = 5) {}
            public function calc(int $a, int $b = 10): int { return $a * 100 + $b; }
        }
        $p = new Ponto(y: 9, x: 1);
        echo $p->x . "," . $p->y . "," . $p->calc(b: 3, a: 2) . "\\n";

        function seq(): Generator {
            yield "um";
            yield "dois";
        }
        $g = seq();
        while ($g->valid()) {
            echo $g->key() . ":" . $g->current() . "\\n";
            $g->next();
        }
        """
        self._executar_snippet_e_comparar(code)


if __name__ == "__main__":
    unittest.main()
