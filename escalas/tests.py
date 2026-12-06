"""Testes das regras da escala. Rode com:  python manage.py test"""

import re
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from alunos.models import Aluno, Impedimento, Pelotao

from . import regras
from .models import EscalaDia, Funcao, Manutencao, Servico

SEGUNDA = date(2026, 3, 9)  # uma segunda-feira


def silencio():
    return open("/dev/null", "w")


def criar_alunos(por_pelotao):
    Aluno.objects.bulk_create([Aluno(numero=pel.numero * 100 + i, nome_guerra=f"AL{pel.numero}_{i}", pelotao=pel)
                               for pel in Pelotao.objects.all() for i in range(1, por_pelotao + 1)])


def texto_pdf(client, dia):
    import io

    from pypdf import PdfReader
    r = client.get(reverse("escala_pdf"), {"data": dia.isoformat()})
    leitor = PdfReader(io.BytesIO(r.content))
    # a escala ocupa uma página só; a 2ª (dias com dispositivo) é o desenho do dispositivo
    assert len(leitor.pages) == 1 or (len(leitor.pages) == 2 and "DISPOSITIVOS DE ORGANIZAÇÃO" in leitor.pages[1].extract_text()), \
        "a escala precisa ter uma página só"
    return leitor.pages[0].extract_text()


class RegrasEscalaTest(TestCase):
    """Com 1.000 alunos (25 pelotões × 40), como no CFAP."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(40)
        self.adia = Funcao.objects.get(nome="Aluno de Dia")
        self.baliz = Funcao.objects.get(nome="Balizador")

    def titulares(self, dia, funcao):
        return list(Servico.objects.filter(data=dia, funcao=funcao, tipo="titular").order_by("companhia__ordem", "vaga"))

    def test_dia_util_tem_todas_as_secoes(self):
        regras.gerar_dia(SEGUNDA)
        e = EscalaDia.objects.get(data=SEGUNDA)
        self.assertEqual(e.modelo.nome, "Dia útil · Parque da Cidade")
        self.assertEqual(len(self.titulares(SEGUNDA, self.adia)), 5)  # 2ª a 6ª CIA
        self.assertEqual(len(self.titulares(SEGUNDA, self.baliz)), 8)
        self.assertTrue(Manutencao.objects.filter(data=SEGUNDA).exists())
        self.assertEqual(regras.vagas_abertas(SEGUNDA), 0)

    def test_domingo_usa_modelo_reduzido(self):
        domingo = SEGUNDA + timedelta(days=6)
        regras.gerar_dia(domingo)
        self.assertEqual(EscalaDia.objects.get(data=domingo).modelo.nome, "Domingo e feriado")
        self.assertFalse(Servico.objects.filter(data=domingo, funcao=self.baliz).exists())
        self.assertFalse(Manutencao.objects.filter(data=domingo).exists())

    def test_aluno_de_dia_e_da_propria_companhia(self):
        regras.gerar_dia(SEGUNDA)
        for s in Servico.objects.filter(data=SEGUNDA, funcao=self.adia).select_related("aluno__pelotao"):
            self.assertEqual(s.aluno.pelotao.companhia_id, s.companhia_id)

    def test_sobreaviso_de_hoje_e_titular_de_amanha(self):
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        for s in Servico.objects.filter(data=SEGUNDA, tipo="sobreaviso"):
            amanha = Servico.objects.get(data=SEGUNDA + timedelta(days=1), funcao=s.funcao, companhia=s.companhia, vaga=s.vaga, tipo="titular")
            self.assertEqual(amanha.aluno_id, s.aluno_id)

    def test_sobreaviso_impedido_nao_vira_titular(self):
        regras.gerar_dia(SEGUNDA)
        sob = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="sobreaviso").first()
        terca = SEGUNDA + timedelta(days=1)
        Impedimento.objects.create(aluno=sob.aluno, tipo="dispensa_medica", inicio=terca, fim=terca)
        regras.gerar_dia(terca)
        tit = Servico.objects.get(data=terca, funcao=self.adia, companhia=sob.companhia, tipo="titular")
        self.assertNotEqual(tit.aluno_id, sob.aluno_id)
        self.assertEqual(tit.aluno.pelotao.companhia_id, sob.companhia_id)

    def test_aluno_de_dia_um_pelotao_por_dia(self):
        """Regra do CFAP: em cada companhia, um pelotão por dia (5ª CIA: 21º, 22º… 25º, 21º…);
        dentro do pelotão, do menor número para o maior, continuando de onde parou."""
        regras.gerar_periodo(SEGUNDA, 11)
        for cia, pels in (("2ª CIA", range(6, 11)), ("5ª CIA", range(21, 26))):
            titulares = [Servico.objects.get(data=SEGUNDA + timedelta(days=k), funcao=self.adia, companhia__nome=cia, tipo="titular").aluno.numero
                         for k in range(11)]
            esperado = [p * 100 + 1 for p in pels] + [p * 100 + 2 for p in pels] + [pels[0] * 100 + 3]
            self.assertEqual(titulares, esperado, cia)

    def test_auxiliar_um_pelotao_por_dia_do_mais_moderno(self):
        """Auxiliar ao Oficial de Dia: todos os pelotões das 5 companhias, o mais moderno de cada um."""
        regras.gerar_periodo(SEGUNDA, 6)
        aux = Funcao.objects.get(nome="Auxiliar ao Oficial de Dia")
        tit = [Servico.objects.get(data=SEGUNDA + timedelta(days=k), funcao=aux, tipo="titular").aluno.numero for k in range(6)]
        pels = [n // 100 for n in tit]
        self.assertEqual(pels, list(range(pels[0], pels[0] + 6)))
        self.assertTrue(all(n % 100 == 40 for n in tit), tit)          # 40 alunos por pelotão: o mais moderno é o 40
        sob = [Servico.objects.get(data=SEGUNDA + timedelta(days=k), funcao=aux, tipo="sobreaviso").aluno.numero for k in range(5)]
        self.assertEqual(sob, tit[1:])                                  # sobreaviso de hoje = titular de amanhã

    def test_impedido_e_pulado_e_entra_na_proxima_passagem(self):
        # 1702 estaria de sobreaviso no dia 6 e titular no dia 7: está de DM nesses dias
        Impedimento.objects.create(aluno=Aluno.objects.get(numero=1702), tipo="dispensa_medica",
                                   inicio=SEGUNDA + timedelta(days=5), fim=SEGUNDA + timedelta(days=6))
        regras.gerar_periodo(SEGUNDA, 12)
        titulares = [Servico.objects.get(data=SEGUNDA + timedelta(days=k), funcao=self.adia, companhia__nome="4ª CIA", tipo="titular").aluno.numero
                     for k in range(12)]
        do17 = [n for n in titulares if n // 100 == 17]
        self.assertEqual(do17, [1701, 1703, 1702], titulares)          # pulado no dia dele, entra na volta seguinte

    def test_balizadores_do_mesmo_pelotao(self):
        regras.gerar_dia(SEGUNDA)
        pels = {s.aluno.pelotao_id for s in Servico.objects.filter(data=SEGUNDA, funcao=self.baliz).select_related("aluno")}
        self.assertEqual(len(pels), 1)

    def test_impedido_nao_e_escalado_nem_a_mao(self):
        a = Aluno.objects.get(numero=601)
        Impedimento.objects.create(aluno=a, tipo="licenca", inicio=SEGUNDA, fim=SEGUNDA + timedelta(days=10))
        regras.gerar_periodo(SEGUNDA, 7)
        self.assertFalse(Servico.objects.filter(aluno=a).exists())
        vaga = Servico.objects.filter(data=SEGUNDA, funcao=self.adia).first()
        ok, msg = regras.definir_vaga(vaga, a)
        self.assertFalse(ok)
        self.assertIn("Licença", msg)

    def test_um_aluno_por_dia(self):
        regras.gerar_dia(SEGUNDA)
        ids = list(Servico.objects.filter(data=SEGUNDA, aluno__isnull=False).values_list("aluno", flat=True))
        self.assertEqual(len(ids), len(set(ids)))

    def test_substituir_usa_sobreaviso_e_repoe(self):
        regras.gerar_dia(SEGUNDA)
        tit = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="titular").select_related("aluno__pelotao", "funcao", "companhia").first()
        sob = Servico.objects.get(data=SEGUNDA, funcao=self.adia, companhia=tit.companhia, tipo="sobreaviso")
        reserva, saindo = sob.aluno, tit.aluno
        Impedimento.objects.create(aluno=saindo, tipo="dispensa_medica", inicio=SEGUNDA, fim=SEGUNDA)
        ok, _ = regras.substituir(tit)
        self.assertTrue(ok)
        tit.refresh_from_db()
        sob.refresh_from_db()
        self.assertEqual(tit.aluno, reserva)
        self.assertIsNotNone(sob.aluno)
        self.assertNotEqual(sob.aluno, reserva)
        self.assertEqual(regras.conflitos(SEGUNDA), [])

    def test_publicar_exige_escala_sem_indisponiveis(self):
        regras.gerar_dia(SEGUNDA)
        call_command("criar_perfis", stdout=silencio())
        u = User.objects.create_superuser("adm", password="x-segura-123")
        self.client.force_login(u)
        tit = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="titular").first()
        Impedimento.objects.create(aluno=tit.aluno, tipo="missao", inicio=SEGUNDA, fim=SEGUNDA)
        self.client.post(reverse("escala_publicar"), {"data": SEGUNDA.isoformat()})
        self.assertEqual(EscalaDia.objects.get(data=SEGUNDA).situacao, "rascunho")
        regras.substituir(tit)
        self.client.post(reverse("escala_publicar"), {"data": SEGUNDA.isoformat()})
        self.assertEqual(EscalaDia.objects.get(data=SEGUNDA).situacao, "publicada")

    def test_documento_oficial(self):
        regras.gerar_dia(SEGUNDA)
        call_command("criar_perfis", stdout=silencio())
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        texto = texto_pdf(self.client, SEGUNDA)
        for trecho in ("ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP", "ALUNO DE DIA DA 2ª CIA", "SEGUNDA-FEIRA",
                       "MANUTENÇÃO DO CFAP", "HASTEAMENTO/ ARRIAMENTO DO PAVILHÃO NACIONAL", "06H45MIN ATÉ O NECESSÁRIO"):
            self.assertIn(trecho, texto)


class CicloEAutomaticoTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(12)
        self.adia = Funcao.objects.get(nome="Aluno de Dia")
        self.baliz = Funcao.objects.get(nome="Balizador")

    def test_ninguem_repete_aluno_de_dia_antes_de_todos_da_cia(self):
        # 2ª CIA tem 5 pelotões × 12 alunos = 60 alunos; 40 dias de escala
        regras.gerar_periodo(SEGUNDA, 40)
        ids = list(Servico.objects.filter(funcao=self.adia, companhia__nome="2ª CIA", tipo="titular")
                   .order_by("data").values_list("aluno", flat=True))
        self.assertEqual(len(ids), len(set(ids)), "um aluno repetiu Aluno de Dia antes de todos da CIA cumprirem")

    def test_balizador_nao_repete_no_ciclo(self):
        regras.gerar_periodo(SEGUNDA, 12)
        ids = list(Servico.objects.filter(funcao=self.baliz).values_list("aluno", flat=True))
        self.assertEqual(len(ids), len(set(ids)))

    def test_escolha_manual_libera_repeticao_e_registra(self):
        from core.models import RegistroAlteracao
        regras.gerar_dia(SEGUNDA)
        ja = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="titular", companhia__nome="2ª CIA").first().aluno
        terca = SEGUNDA + timedelta(days=3)
        regras.gerar_dia(terca)
        vaga = Servico.objects.get(data=terca, funcao=self.adia, tipo="titular", companhia__nome="2ª CIA")
        ok, msg = regras.definir_vaga(vaga, ja)
        self.assertTrue(ok)
        self.assertIn("mesmo já tendo cumprido", msg)
        self.assertTrue(RegistroAlteracao.objects.filter(texto__contains="repetição autorizada manualmente").exists())

    def test_geracao_automatica_nao_repete_quem_ja_cumpriu(self):
        regras.gerar_periodo(SEGUNDA, 3)
        primeiros = set(Servico.objects.filter(funcao=self.adia, tipo="titular").values_list("aluno", flat=True))
        regras.gerar_periodo(SEGUNDA + timedelta(days=3), 10)
        depois = set(Servico.objects.filter(funcao=self.adia, tipo="titular", data__gte=SEGUNDA + timedelta(days=3)).values_list("aluno", flat=True))
        self.assertFalse(primeiros & depois)

    def test_escolha_manual_bloqueia_outra_companhia(self):
        regras.gerar_dia(SEGUNDA)
        vaga = Servico.objects.get(data=SEGUNDA, funcao=self.adia, tipo="titular", companhia__nome="2ª CIA")
        de_fora = Aluno.objects.get(numero=3006)
        ok, msg = regras.definir_vaga(vaga, de_fora)
        self.assertFalse(ok)
        self.assertIn("6ª CIA", msg)

    def test_geracao_automatica_mantem_proximos_dias(self):
        from django.utils import timezone

        from core.models import Configuracao
        cfg = Configuracao.atual()
        cfg.dias_antecedencia = 3
        cfg.save()
        call_command("gerar_escalas_automaticas", stdout=silencio())
        hoje = timezone.localdate()
        self.assertEqual(EscalaDia.objects.filter(data__range=(hoje, hoje + timedelta(days=3))).count(), 4)
        # rodar de novo não altera nada
        antes = list(Servico.objects.order_by("pk").values_list("pk", "aluno"))
        call_command("gerar_escalas_automaticas", stdout=silencio())
        self.assertEqual(antes, list(Servico.objects.order_by("pk").values_list("pk", "aluno")))

    def test_publicacao_automatica_opcional(self):
        from django.utils import timezone

        from core.models import Configuracao
        cfg = Configuracao.atual()
        cfg.dias_antecedencia, cfg.publicar_automaticamente = 1, True
        cfg.save()
        regras.garantir_escalas(forcar=True)
        self.assertTrue(EscalaDia.objects.filter(data=timezone.localdate(), situacao="publicada").exists())

    def test_desligada_nao_gera_ao_abrir(self):
        from core.models import Configuracao
        cfg = Configuracao.atual()
        cfg.gerar_automaticamente = False
        cfg.save()
        self.assertEqual(regras.garantir_escalas(), [])
        self.assertFalse(EscalaDia.objects.exists())


class DocumentoPdfTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        for pel in Pelotao.objects.all():
            for i in range(1, 11):
                Aluno.objects.create(numero=pel.numero * 100 + i, nome_guerra=f"AL{pel.numero}_{i}", pelotao=pel)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))

    def test_gerar_escala_cria_documento_pdf_numa_pagina(self):
        import io

        from pypdf import PdfReader
        r = self.client.post(reverse("escala_gerar_documento"), {"data": SEGUNDA.isoformat()})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(EscalaDia.objects.get(data=SEGUNDA).modelo.nome, "Dia útil · Parque da Cidade")
        pdf = self.client.get(reverse("escala_pdf"), {"data": SEGUNDA.isoformat(), "baixar": "1"})
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertIn("attachment", pdf["Content-Disposition"])
        leitor = PdfReader(io.BytesIO(pdf.content))
        # escala numa página + 2ª página com o desenho do dispositivo do dia
        self.assertEqual(len(leitor.pages), 2)
        texto = leitor.pages[0].extract_text()
        self.assertRegex(texto, r"DISPOSITIVO [123] DE ORGANIZAÇÃO DA TROPA")
        self.assertIn("AL SD PM 601", texto)
        anexo = leitor.pages[1].extract_text()
        self.assertIn("DISPOSITIVOS DE ORGANIZAÇÃO DA TROPA", anexo)
        self.assertIn("VANGUARDA", anexo)
        # o destaque amarelo é clicável e leva à 2ª página; a 2ª página tem o "voltar"
        links = [a.get_object() for a in leitor.pages[0].get("/Annots", [])]
        self.assertTrue(any(l.get("/Subtype") == "/Link" for l in links))
        self.assertTrue(leitor.pages[1].get("/Annots"))
        # sem o anexo (Configuração), volta a ser uma página só
        from core.models import Configuracao
        cfg = Configuracao.atual()
        cfg.disp_anexo = False
        cfg.save()
        pdf = self.client.get(reverse("escala_pdf"), {"data": SEGUNDA.isoformat(), "baixar": "1"})
        self.assertEqual(len(PdfReader(io.BytesIO(pdf.content)).pages), 1)

    def test_tela_de_alunos_e_escala_sem_grade_de_monitor(self):
        for nome in ("escala", "alunos"):
            self.assertNotContains(self.client.get(reverse(nome)), "Monitores: Grade")
        self.assertContains(self.client.get(reverse("monitores")), "Monitores: Grade")


class EdicaoETrocaTest(TestCase):
    """Painel “Trocar”, edição do documento só da escala do dia e “Gerar e baixar PDF”."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        self.adia = Funcao.objects.get(nome="Aluno de Dia")

    def test_gerar_e_baixar_pdf_direto(self):
        r = self.client.post(reverse("escala_gerar_documento"), {"data": SEGUNDA.isoformat(), "baixar": "1"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("baixar=1", r["Location"])
        pdf = self.client.get(r["Location"])
        self.assertIn("attachment", pdf["Content-Disposition"])
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_domingo_sai_com_cia_cfp(self):
        domingo = SEGUNDA - timedelta(days=1)
        regras.gerar_dia(domingo)
        self.assertIn("ALUNO DE DIA DA 2ª CIA CFP", texto_pdf(self.client, domingo))

    def test_editar_documento_vale_so_para_a_escala_do_dia(self):
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        url = reverse("escala_editar_documento")
        tela = self.client.get(url, {"data": SEGUNDA.isoformat()})
        self.assertEqual(tela.status_code, 200)
        dados = {k: v for k, v in tela.context["info"].items() if k.startswith("horario_")}
        dados.update({"data": SEGUNDA.isoformat(), "acao": "salvar", "alcance": "dia", "titulo": "ESCALA ESPECIAL",
                      "turma": "CFP 2026/2027 | 6º AO 30º PELOTÕES | FORMATURA ÀS 08H00",
                      "textos": "OBS: TEXTO NOVO\n\nTITULO NOVO:\na) item novo",
                      "horario_aluno_de_dia": "07H00 ATÉ O NECESSÁRIO",
                      f"nome_{self.adia.pk}": "ALUNO DE DIA", "nova_local": "ANEXO III"})
        self.client.post(url, dados)
        texto = texto_pdf(self.client, SEGUNDA)
        for trecho in ("ESCALA ESPECIAL", "FORMATURA ÀS 08H00", "TEXTO NOVO", "a) item novo", "07H00 ATÉ O NECESSÁRIO", "ANEXO III"):
            self.assertIn(trecho, texto)
        self.assertNotIn("PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA", texto)
        # o dia seguinte continua no padrão
        self.assertIn("ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP", texto_pdf(self.client, SEGUNDA + timedelta(days=1)))
        # voltar ao padrão
        self.client.post(url, {"data": SEGUNDA.isoformat(), "acao": "padrao", "alcance": "dia"})
        self.assertEqual(regras.formato_sem_controle(EscalaDia.objects.get(data=SEGUNDA).ajustes), {})
        self.assertIn("PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA", texto_pdf(self.client, SEGUNDA))

    def test_trocar_mostra_motivo_de_cada_aluno(self):
        regras.gerar_dia(SEGUNDA)
        vaga = Servico.objects.get(data=SEGUNDA, funcao=self.adia, companhia__nome="2ª CIA", tipo="titular")
        livre = Aluno.objects.filter(pelotao__numero=7).exclude(servicos__data=SEGUNDA).first()
        Impedimento.objects.create(aluno=livre, tipo="dispensa_medica", inicio=SEGUNDA, fim=SEGUNDA + timedelta(days=1))
        outra_cia = Aluno.objects.filter(pelotao__numero=12).exclude(servicos__data=SEGUNDA).first()
        r = self.client.get(reverse("escala_trocar", args=[vaga.pk]), {"busca": str(livre.numero)})
        self.assertContains(r, f"DM até {(SEGUNDA + timedelta(days=1)):%d/%m} (pode a partir de {(SEGUNDA + timedelta(days=2)):%d/%m})")
        r = self.client.get(reverse("escala_trocar", args=[vaga.pk]), {"busca": str(outra_cia.numero)})
        self.assertContains(r, "É da 3ª CIA")
        fila = regras.candidatos(vaga)
        self.assertEqual(len(fila), 20)
        self.assertTrue(all(c["aluno"].companhia.nome == "2ª CIA" for c in fila))


class AjudaDocumento:
    ALCANCE = "dia"

    TIRO = {
        "novo_titulo": "INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE", "novo_posicao": "depois_balizamento",
        "novo_cor_titulo": "azul", "novo_cor_texto_titulo": "preto", "novo_cor_colunas": "cinza",
        "novo_colunas": "PELOTÕES | LOCAL | OFICIAL DE SEGURANÇA | HORÁRIO",
        "novo_linhas": "6°, 7° E 8° PEL | CTSB | 1° TEN VALDEIR | CONCENTRAÇÃO NO CFAP // 05H45MIN\n9° E 12º PEL | IESP | 2° TEN DANILO |",
        "novo_notas": "UNIFORME: 5º A MANGA ARRIADA\nEQUIPAMENTO: COLETE BALÍSTICO",
    }

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        self.url = reverse("escala_editar_documento")

    def postar(self, dia, extra):
        tela = self.client.get(self.url, {"data": dia.isoformat()})
        info = tela.context["info"]
        dados = {k: v for k, v in info.items() if k.startswith("horario_")}
        dados.update({"data": dia.isoformat(), "acao": "salvar", "alcance": self.ALCANCE, "titulo": info["titulo"],
                      "turma": tela.context["turma_texto"], "textos": tela.context["textos_texto"],
                      "bloco_total": str(len(tela.context["blocos"]))})
        for i, b in enumerate(tela.context["blocos"]):
            for c, v in b.items():
                dados[f"bloco_{i}_{c}"] = v
        dados.update(extra)
        return self.client.post(self.url, dados)

    def conteudo_pdf(self, dia):
        import io

        from pypdf import PdfReader
        r = self.client.get(reverse("escala_pdf"), {"data": dia.isoformat()})
        leitor = PdfReader(io.BytesIO(r.content))
        self.assertIn(len(leitor.pages), (1, 2))   # 2ª página = desenho do dispositivo
        return leitor.pages[0].extract_text(), leitor.pages[0].get_contents().get_data().decode("latin1")



class SecoesExtrasTest(AjudaDocumento, TestCase):
    """Acrescentar ao documento o que não é padrão (ex.: instrução de tiro de 02/12/2026), só no dia."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        self.url = reverse("escala_editar_documento")

    def test_adicionar_secao_e_destaque(self):
        self.postar(SEGUNDA, dict(self.TIRO, destaque_turma="dispositivo 1 de organização da tropa"))
        texto, conteudo = self.conteudo_pdf(SEGUNDA)
        for t in ("INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE", "OFICIAL DE SEGURANÇA", "1° TEN VALDEIR",
                  "05H45MIN", "UNIFORME: 5º A MANGA ARRIADA", "DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA"):
            self.assertIn(t, texto)
        self.assertIn(".356863 .607843 .835294 rg", conteudo)  # azul 5B9BD5 da faixa
        self.assertIn("1 0 0 rg", conteudo)                        # destaque em vermelho
        # a seção sai também no Excel
        import io

        from openpyxl import load_workbook
        xlsx = self.client.get(reverse("escala_xlsx"), {"data": SEGUNDA.isoformat()})
        valores = [c.value for linha in load_workbook(io.BytesIO(xlsx.content)).active.iter_rows() for c in linha]
        self.assertIn("INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE", valores)
        self.assertIn("CONCENTRAÇÃO NO CFAP\n05H45MIN", valores)
        # o outro dia continua no padrão
        self.assertNotIn("ESTANDE", self.conteudo_pdf(SEGUNDA + timedelta(days=1))[0])

    def test_tirar_secao(self):
        self.postar(SEGUNDA, self.TIRO)
        self.postar(SEGUNDA, {"bloco_0_apagar": "1"})
        self.assertNotIn("ESTANDE", self.conteudo_pdf(SEGUNDA)[0])

    def test_guardar_e_usar_em_outro_dia(self):
        from .models import SecaoGuardada
        self.postar(SEGUNDA, dict(self.TIRO, novo_guardar="1"))
        g = SecaoGuardada.objects.get()
        self.assertEqual(g.nome, "INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE")
        terca = SEGUNDA + timedelta(days=1)
        self.postar(terca, {"usar_guardada": str(g.pk), "usar_guardada_posicao": "depois_missao"})
        self.assertIn("ESTANDE", self.conteudo_pdf(terca)[0])
        self.assertEqual(EscalaDia.objects.get(data=terca).ajustes["blocos"][0]["posicao"], "depois_missao")

    def test_copiar_de_outro_dia(self):
        self.postar(SEGUNDA, dict(self.TIRO, destaque_turma="DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA"))
        terca = SEGUNDA + timedelta(days=1)
        self.postar(terca, {"copiar_de": SEGUNDA.isoformat()})
        texto = self.conteudo_pdf(terca)[0]
        self.assertIn("ESTANDE", texto)
        self.assertIn("DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA", texto)


class FormatoDaquiParaFrenteTest(AjudaDocumento, TestCase):
    ALCANCE = "frente"
    """O formato montado num dia continua nos dias seguintes até ser mudado; os alunos seguem o rodízio."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        self.url = reverse("escala_editar_documento")
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))   # terça já gerada antes da mudança

    def test_proximos_dias_seguem_o_formato_e_o_rodizio(self):
        self.postar(SEGUNDA, dict(self.TIRO, destaque_turma="DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA"))
        terca, quarta = SEGUNDA + timedelta(days=1), SEGUNDA + timedelta(days=2)
        regras.gerar_dia(quarta)                          # gerada depois da mudança
        for dia in (terca, quarta):
            texto = self.conteudo_pdf(dia)[0]
            self.assertIn("ESTANDE", texto, dia)
            # o número do dispositivo não é copiado: cada dia segue o rodízio
            d = EscalaDia.objects.get(data=dia).dispositivo
            self.assertIn(f"DISPOSITIVO {d} DE ORGANIZAÇÃO DA TROPA", texto, dia)
        adia = Funcao.objects.get(nome="Aluno de Dia")
        alunos = {d: Servico.objects.get(data=d, funcao=adia, companhia__nome="2ª CIA", tipo="titular").aluno_id
                  for d in (SEGUNDA, terca, quarta)}
        self.assertEqual(len(set(alunos.values())), 3)    # alunos diferentes: o rodízio continua
        # sábado tem o formato próprio
        sabado = SEGUNDA + timedelta(days=5)
        regras.gerar_dia(sabado)
        self.assertNotIn("ESTANDE", self.conteudo_pdf(sabado)[0])

    def test_tirar_daqui_para_frente(self):
        self.postar(SEGUNDA, self.TIRO)
        terca = SEGUNDA + timedelta(days=1)
        self.postar(terca, {"bloco_0_apagar": "1"})       # tirou na terça
        quarta = SEGUNDA + timedelta(days=2)
        regras.gerar_dia(quarta)
        self.assertIn("ESTANDE", self.conteudo_pdf(SEGUNDA)[0])
        self.assertNotIn("ESTANDE", self.conteudo_pdf(terca)[0])
        self.assertNotIn("ESTANDE", self.conteudo_pdf(quarta)[0])

    def test_so_neste_dia_nao_passa_adiante(self):
        self.postar(SEGUNDA, dict(self.TIRO, alcance="dia"))
        self.assertNotIn("ESTANDE", self.conteudo_pdf(SEGUNDA + timedelta(days=1))[0])
        quarta = SEGUNDA + timedelta(days=2)
        regras.gerar_dia(quarta)
        self.assertNotIn("ESTANDE", self.conteudo_pdf(quarta)[0])

    def test_dia_so_neste_dia_no_meio_nao_interrompe(self):
        self.postar(SEGUNDA, self.TIRO)
        terca = SEGUNDA + timedelta(days=1)
        self.postar(terca, {"bloco_0_apagar": "1", "alcance": "dia"})   # terça diferente, só nela
        quarta = SEGUNDA + timedelta(days=2)
        regras.gerar_dia(quarta)
        self.assertNotIn("ESTANDE", self.conteudo_pdf(terca)[0])
        self.assertIn("ESTANDE", self.conteudo_pdf(quarta)[0])         # quarta volta ao formato de segunda

    def test_voltar_ao_padrao_daqui_para_frente(self):
        self.postar(SEGUNDA, self.TIRO)
        terca = SEGUNDA + timedelta(days=1)
        self.client.post(self.url, {"data": terca.isoformat(), "acao": "padrao", "alcance": "frente"})
        quarta = SEGUNDA + timedelta(days=2)
        regras.gerar_dia(quarta)
        self.assertNotIn("ESTANDE", self.conteudo_pdf(quarta)[0])


class EditorVisualTest(TestCase):
    """Editar a escala como no Excel: cores, textos, seções, linhas tiradas; vale daqui para frente."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        regras.gerar_dia(SEGUNDA)
        self.url = reverse("escala_editor") + f"?data={SEGUNDA.isoformat()}"

    def salvar(self, dados):
        import json
        return self.client.post(self.url, json.dumps(dados), content_type="application/json").json()

    def test_tela_abre_com_a_grade(self):
        r = self.client.get(self.url)
        self.assertContains(r, "MANUTENÇÃO DO CFAP")
        self.assertContains(r, 'id="ed-tab"')

    def test_cores_textos_secao_e_linha_tirada(self):
        import io

        from openpyxl import load_workbook
        r = self.salvar({
            "alcance": "frente",
            "estilos": {"manut_titulo:0": {"fundo": "5B9BD5", "cor": "FFFFFF"}, "x:0": {"fundo": "<script>"}},
            "textos_celula": {"escalante:0": "ESCALANTE: SD PM TESTE"},
            "ocultas": ["turma_2"],
            "destaque_turma": "dispositivo 1 de organização da tropa",
            "blocos": [{"id": "tiro", "posicao": "depois_balizamento", "titulo": "INSTRUÇÃO DE TIRO - ESTANDE",
                        "cor_titulo": "azul", "colunas": "PELOTÕES | LOCAL | HORÁRIO",
                        "linhas": "6° PEL | CTSB | 05H45MIN\n7° PEL | IESP |", "notas": "UNIFORME: 5º A"}],
        })
        self.assertTrue(r["ok"])
        aj = EscalaDia.objects.get(data=SEGUNDA).ajustes
        self.assertNotIn("x:0", aj["estilos"])                        # cor inválida é descartada
        texto = texto_pdf(self.client, SEGUNDA)
        for t in ("INSTRUÇÃO DE TIRO - ESTANDE", "CTSB", "UNIFORME: 5º A", "ESCALANTE: SD PM TESTE",
                  "DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA"):
            self.assertIn(t, texto)
        self.assertEqual(texto.count("DISPOSITIVO"), 1)                  # só o destaque; a linha da turma foi tirada
        # Excel: azul com letra branca na manutenção
        wb = load_workbook(io.BytesIO(self.client.get(reverse("escala_xlsx"), {"data": SEGUNDA.isoformat()}).content))
        cel = next(c for l in wb.active.iter_rows() for c in l if c.value == "MANUTENÇÃO DO CFAP")
        self.assertEqual(cel.fill.fgColor.rgb[-6:], "5B9BD5")
        self.assertEqual(cel.font.color.rgb[-6:], "FFFFFF")
        # o dia seguinte nasce igual, com outros alunos
        terca = SEGUNDA + timedelta(days=1)
        regras.gerar_dia(terca)
        texto2 = texto_pdf(self.client, terca)
        self.assertIn("INSTRUÇÃO DE TIRO - ESTANDE", texto2)
        self.assertEqual(texto2.count("DISPOSITIVO"), 1)
        adia = Funcao.objects.get(nome="Aluno de Dia")
        a1, a2 = (Servico.objects.get(data=d, funcao=adia, companhia__nome="2ª CIA", tipo="titular").aluno_id for d in (SEGUNDA, terca))
        self.assertNotEqual(a1, a2)

    def test_voltar_ao_padrao_tira_tudo(self):
        self.salvar({"alcance": "frente", "ocultas": ["turma_2"], "blocos": [{"id": "a", "titulo": "X", "colunas": "A | B"}]})
        self.client.post(reverse("escala_editar_documento"), {"data": SEGUNDA.isoformat(), "acao": "padrao", "alcance": "frente"})
        texto = texto_pdf(self.client, SEGUNDA)
        self.assertRegex(texto, r"DISPOSITIVO \d")
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        self.assertEqual(regras.formato_sem_controle(EscalaDia.objects.get(data=SEGUNDA + timedelta(days=1)).ajustes), {})

    def test_sem_permissao_nao_salva(self):
        from django.contrib.auth.models import Group
        call_command("criar_perfis", stdout=silencio())
        u = User.objects.create_user("capitao_t", password="x-segura-123")
        u.groups.set([Group.objects.get(name="Comando")])
        self.client.force_login(u)
        import json
        r = self.client.post(self.url, json.dumps({"ocultas": ["turma_2"]}), content_type="application/json")
        self.assertEqual(r.status_code, 403)


class DocumentoEditavelTest(TestCase):
    """Aba Documento: tudo editável na própria folha (Oficial de Dia, manutenção, alunos)."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        regras.gerar_dia(SEGUNDA)
        self.url = reverse("escala_editor") + f"?data={SEGUNDA.isoformat()}"

    def salvar(self, dados):
        import json
        return self.client.post(self.url, json.dumps(dados), content_type="application/json").json()

    def test_aba_no_menu_e_dia_sem_escala(self):
        r = self.client.get(reverse("escala_editor"), {"data": (SEGUNDA + timedelta(days=30)).isoformat()})
        self.assertContains(r, ">Documento</a>")
        self.assertContains(r, "Gerar a escala deste dia")

    def test_oficial_e_manutencao_valem_so_no_dia(self):
        r = self.salvar({"alcance": "frente", "oficial_dia": "2° ten pm valnise", "adjunto": "SUB TEN PM CORDOVIL",
                         "textos_dia": {"manut_0:3": "24° PELOTÃO"}, "textos_celula": {"escalante:0": "ESCALANTE: SD PM X"}})
        self.assertTrue(r["ok"])
        texto = texto_pdf(self.client, SEGUNDA)
        for t in ("OFICIAL DE DIA: 2° TEN PM VALNISE", "ADJUNTO AO OF. DE DIA: SUB TEN PM CORDOVIL", "24° PELOTÃO", "ESCALANTE: SD PM X"):
            self.assertIn(t, texto)
        terca = SEGUNDA + timedelta(days=1)
        regras.gerar_dia(terca)
        aj = EscalaDia.objects.get(data=terca).ajustes
        self.assertNotIn("textos_dia", aj)                                  # manutenção à mão não passa adiante
        self.assertEqual(aj["textos_celula"]["escalante:0"], "ESCALANTE: SD PM X")   # formato passa
        self.assertEqual(EscalaDia.objects.get(data=terca).oficial_dia, "")

    def test_trocar_aluno_pela_celula(self):
        import json
        vaga = Servico.objects.get(data=SEGUNDA, funcao__nome="Aluno de Dia", companhia__nome="2ª CIA", tipo="titular")
        lista = self.client.get(reverse("escala_vaga_candidatos", args=[vaga.pk])).json()
        livre = next(c for c in lista["candidatos"] if c["nivel"] == "ok")
        r = self.client.post(reverse("escala_vaga_json", args=[vaga.pk]), json.dumps({"aluno": livre["numero"]}),
                             content_type="application/json").json()
        self.assertTrue(r["ok"])
        vaga.refresh_from_db()
        self.assertEqual(vaga.aluno.numero, livre["numero"])
        outra_cia = Aluno.objects.filter(pelotao__numero=12).first()
        r = self.client.post(reverse("escala_vaga_json", args=[vaga.pk]), json.dumps({"aluno": outra_cia.numero}),
                             content_type="application/json").json()
        self.assertFalse(r["ok"])                                           # regras continuam valendo


class FormatacaoTextoTest(TestCase):
    """Alinhamento, negrito, itálico e tamanho da letra (como no Excel), no PDF e no Excel."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(10)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        regras.gerar_dia(SEGUNDA)
        self.url = reverse("escala_editor") + f"?data={SEGUNDA.isoformat()}"

    def test_formatacao_no_pdf_e_no_excel(self):
        import io
        import json

        from openpyxl import load_workbook
        r = self.client.post(self.url, json.dumps({"alcance": "frente", "estilos": {
            "escalante:0": {"alinhar": "right", "negrito": False, "italico": True, "tam": 9.0, "valign": "top"},
            "titulo:0": {"alinhar": "invalido", "tam": 99},
        }}), content_type="application/json").json()
        self.assertTrue(r["ok"])
        aj = EscalaDia.objects.get(data=SEGUNDA).ajustes["estilos"]
        self.assertEqual(aj["escalante:0"], {"alinhar": "right", "negrito": False, "italico": True, "tam": 9.0, "valign": "top"})
        self.assertNotIn("titulo:0", aj)                         # valores inválidos descartados
        pdf = self.client.get(reverse("escala_pdf"), {"data": SEGUNDA.isoformat()}).content
        self.assertIn(b"Helvetica-Oblique", pdf)                  # itálico sem negrito no PDF
        wb = load_workbook(io.BytesIO(self.client.get(reverse("escala_xlsx"), {"data": SEGUNDA.isoformat()}).content))
        cel = next(c for l in wb.active.iter_rows() for c in l if str(c.value or "").startswith("ESCALANTE"))
        self.assertEqual((cel.alignment.horizontal, cel.alignment.vertical, cel.font.bold, cel.font.italic), ("right", "top", False, True))
        r = self.client.get(self.url)
        self.assertContains(r, 'data-ed="alinhar" data-v="right"')


class DispositivoTest(TestCase):
    """Rodízio dos dispositivos de organização da tropa (dias úteis), configurável."""

    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        criar_alunos(5)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))

    def dispositivos(self, inicio, dias):
        out = []
        for k in range(dias):
            d = inicio + timedelta(days=k)
            regras.gerar_dia(d)
            m = re.search(r"DISPOSITIVO (\d) DE ORGANIZA", texto_pdf(self.client, d))
            out.append(int(m.group(1)) if m else None)
        return out

    def test_padrao_descendo_como_as_escalas_assinadas(self):
        # 30/11/2026 = 3, 01/12 = 2, 02/12 = 1 (assinadas); quinta 3; sexta 2; fim de semana sem; segunda 1
        self.assertEqual(self.dispositivos(date(2026, 11, 30), 8), [3, 2, 1, 3, 2, None, None, 1])

    def test_vai_em_destaque_na_linha_do_horario(self):
        import io
        from openpyxl import load_workbook
        regras.gerar_dia(date(2026, 12, 1))
        e = EscalaDia.objects.get(data=date(2026, 12, 1))
        texto = texto_pdf(self.client, e.data)
        self.assertEqual(texto.count("DISPOSITIVO"), 1)
        self.assertIn("DISPOSITIVO 2 DE ORGANIZAÇÃO DA TROPA", texto)
        wb = load_workbook(io.BytesIO(self.client.get(reverse("escala_xlsx"), {"data": e.data.isoformat()}).content))
        cel = next(c for l in wb.active.iter_rows() for c in l if c.value == "DISPOSITIVO 2 DE ORGANIZAÇÃO DA TROPA")
        self.assertEqual((cel.fill.fgColor.rgb[-6:], cel.font.color.rgb[-6:]), ("FFFF00", "FF0000"))
        # sábado não tem dispositivo
        regras.gerar_dia(date(2026, 12, 5))
        self.assertNotIn("DISPOSITIVO", texto_pdf(self.client, date(2026, 12, 5)))

    def test_subindo_e_fixo(self):
        from core.models import Configuracao
        cfg = Configuracao.atual()
        cfg.disp_modo = "subindo"
        cfg.save()
        self.assertEqual(self.dispositivos(date(2026, 12, 2), 3), [1, 2, 3])
        cfg.disp_modo, cfg.disp_fixo_seg = "fixo", 2
        cfg.save()
        self.assertEqual(self.dispositivos(date(2026, 12, 7), 1), [2])

    def test_escala_ja_gerada_nao_muda(self):
        from core.models import Configuracao
        regras.gerar_dia(date(2026, 12, 2))
        cfg = Configuracao.atual()
        cfg.disp_ref_n = 3
        cfg.save()
        self.assertIn("DISPOSITIVO 1 DE ORGANIZA", texto_pdf(self.client, date(2026, 12, 2)))
