from django.test import SimpleTestCase

from .documento import preparar_bloco
from .grade import C, aplicar_edicoes


class DividirEJuntarTests(SimpleTestCase):
    def test_linha_dividida_em_colunas(self):
        linhas = [{"chave": "txt_1_1", "secao": "textos", "pode_ocultar": True,
                   "celulas": [C("a) Zelar pela disciplina", 0, 4, chave="txt_1_1:0")]}]
        g = aplicar_edicoes(linhas, {"divisoes": {"txt_1_1": [1, 3, 1]}, "textos_celula": {"txt_1_1:1": "COL 2"}})
        cels = g[0]["celulas"]
        self.assertEqual([(c["c0"], c["c1"]) for c in cels], [(0, 0), (1, 3), (4, 4)])
        self.assertEqual(cels[0]["texto"], "a) Zelar pela disciplina")
        self.assertEqual(cels[1]["texto"], "COL 2")

    def test_divisao_invalida_e_ignorada(self):
        linhas = [{"chave": "x", "secao": "textos", "pode_ocultar": True, "celulas": [C("t", 0, 4, chave="x:0")]}]
        self.assertEqual(len(aplicar_edicoes(linhas, {"divisoes": {"x": [2, 2]}})[0]["celulas"]), 1)

    def test_larguras_da_secao(self):
        b = preparar_bloco({"titulo": "T", "colunas": "A | B | C", "linhas": "1 | 2 | 3", "larguras": [1, 3, 1]})
        self.assertEqual(b["faixas"], [(0, 0), (1, 3), (4, 4)])
        b = preparar_bloco({"titulo": "T", "colunas": "A | B | C", "linhas": "1 | 2 | 3", "larguras": [1, 1]})
        self.assertEqual(b["faixas"], [(0, 1), (2, 3), (4, 4)])
