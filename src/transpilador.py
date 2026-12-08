import sys
from lark import Lark, Transformer

class PhpParaCpp(Transformer):
    def __init__(self):
        super().__init__()
        self.funcoes_cpp = []
        # Pilha de escopos para saber se uma variável já foi declarada
        self.escopos = [set()]

    def _limpar_var(self, var_token):
        return str(var_token).lstrip("$")

    def _registrar_var(self, nome):
        escopo_atual = self.escopos[-1]
        if nome not in escopo_atual:
            escopo_atual.add(nome)
            return True  # Primeira vez (precisa declarar tipo)
        return False     # Já existe (apenas atribui)

    # --- Literais e Variáveis ---
    def lit_int(self, items):    return str(items[0])
    def lit_float(self, items):  return str(items[0])
    def lit_bool(self, items):   return str(items[0])
    def lit_string(self, items): return f'"{str(items[0])[1:-1]}"'
    def var_ref(self, items):    return self._limpar_var(items[0])

    # --- Expressões ---
    def op_binaria(self, items):
        esq, op, dir_ = items
        mapa_ops = {"and": "&&", "or": "||"}
        op_cpp = mapa_ops.get(str(op), str(op))
        return f"({esq} {op_cpp} {dir_})"

    def op_nao(self, items):
        return f"(!{items[1]})"

    # --- Comandos ---
    def atribuicao(self, items):
        nome = self._limpar_var(items[0])
        valor = items[1]
        if self._registrar_var(nome):
            # Se for string literal, declara como string; caso contrário, double
            if str(valor).startswith('"'):
                return f"string {nome} = {valor};"
            return f"double {nome} = {valor};"
        return f"{nome} = {valor};"

    def entrada(self, items):
        nome = self._limpar_var(items[0])
        if self._registrar_var(nome):
            return f"double {nome};\n    cin >> {nome};"
        return f"cin >> {nome};"

    def echo_cmd(self, items):
        partes = " << ".join(items)
        return f"cout << {partes} << endl;"

    def bloco(self, items):
        linhas = "\n    ".join(str(cmd) for cmd in items if cmd)
        return f"{{\n    {linhas}\n}}"

    def if_cmd(self, items):
        cond, bloco_if, *restante = items
        res = f"if ({cond}) {bloco_if}"
        for parte in restante:
            res += f" {parte}"
        return res

    def elseif_part(self, items):
        return f"else if ({items[0]}) {items[1]}"

    def else_part(self, items):
        return f"else {items[0]}"

    def while_cmd(self, items):
        return f"while ({items[0]}) {items[1]}"

    def params(self, items):
        nomes = [self._limpar_var(p) for p in items]
        for n in nomes:
            self.escopos[-1].add(n)
        return ", ".join(f"double {n}" for n in nomes)

    def func_decl(self, items):
        nome_func = str(items[0])
        if len(items) == 3:
            parametros, corpo = items[1], items[2]
        else:
            parametros, corpo = "", items[1]

        self.funcoes_cpp.append(f"double {nome_func}({parametros}) {corpo}")
        return ""  # Não vai para dentro do main()

    def args(self, items):
        return ", ".join(items)

    def func_call(self, items):
        nome = str(items[0])
        argumentos = items[1] if len(items) > 1 else ""
        return f"{nome}({argumentos})"

    def func_call_stmt(self, items):
        return f"{items[0]};"

    def return_cmd(self, items):
        return f"return {items[0]};" if items else "return;"

    def start(self, items):
        comandos_main = "\n    ".join(str(c) for c in items if c)
        funcoes = "\n\n".join(self.funcoes_cpp)

        return (
            "#include <iostream>\n"
            "#include <string>\n"
            "using namespace std;\n\n"
            f"{funcoes}\n\n"
            "int main() {\n"
            f"    {comandos_main}\n"
            "    return 0;\n"
            "}\n"
        )

def transpilar(arquivo_php, arquivo_cpp):
    with open("gramatica.lark", "r", encoding="utf-8") as f:
        gramatica = f.read()

    with open(arquivo_php, "r", encoding="utf-8") as f:
        codigo_php = f.read()

    parser = Lark(gramatica, parser="lalr")
    arvore = parser.parse(codigo_php)

    codigo_cpp = PhpParaCpp().transform(arvore)

    with open(arquivo_cpp, "w", encoding="utf-8") as f:
        f.write(codigo_cpp)

    print(f"Sucesso! Arquivo '{arquivo_cpp}' gerado.")

if __name__ == "__main__":
    entrada = sys.argv[1] if len(sys.argv) > 1 else "teste.php"
    saida = sys.argv[2] if len(sys.argv) > 2 else "saida.cpp"
    transpilar(entrada, saida)