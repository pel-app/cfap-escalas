"""Cria a estrutura padrão do CFAP: companhias e pelotões, funções da escala,
modelos (Dia útil, Sábado, Domingo e feriado), locais de manutenção, textos de
atribuições, tipos de material e perfis de acesso. Não cria pessoas.
Pode ser executado várias vezes sem duplicar nada.

    python manage.py configurar_inicial
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand

from alunos.models import Companhia, Pelotao
from core.models import Configuracao
from escalas.models import Funcao, ItemModelo, LocalManutencao, ModeloEscala, TextoAtribuicao
from materiais.models import TipoMaterial

TURMA = "CFP 2026/2027"

# companhia -> pelotões
COMPANHIAS = [
    ("2ª CIA", range(6, 11)),
    ("3ª CIA", range(11, 16)),
    ("4ª CIA", range(16, 21)),
    ("5ª CIA", range(21, 26)),
    ("6ª CIA", range(26, 31)),
]

# nome, seção, por_companhia, vagas, sobreaviso, mesmo_pelotão, horário, ordem
# como cada função sai escrita no documento oficial
NOMES_DOCUMENTO = {
    "Hasteamento / Arriamento do Pavilhão Nacional": "HASTEAMENTO/ ARRIAMENTO DO PAVILHÃO NACIONAL",
    "Mestre de Cerimônia / Cerimonialista": "MESTRE DE CERIMONIA / CERIMONIALISTA",
}

FUNCOES = [
    ("Auxiliar ao Oficial de Dia", "cabecalho", False, 1, True, False, "", 5),
    ("Balizador", "balizamento", False, 8, False, True, "06H00/19H00", 10),
    ("Aluno de Dia", "aluno_de_dia", True, 1, True, False, "06H45MIN ATÉ O NECESSÁRIO", 20),
    ("Hasteamento / Arriamento do Pavilhão Nacional", "missao", False, 2, False, True, "A CARGO DO OFICIAL DE DIA", 30),
    ("Auxiliar na Dobra do Pavilhão Nacional", "missao", False, 2, False, True, "A CARGO DO OFICIAL DE DIA", 31),
    ("Mestre de Cerimônia / Cerimonialista", "missao", False, 2, False, True, "A CARGO DO OFICIAL DE DIA", 32),
]

# um pelotão por dia (como nas escalas do CFAP):
#  Aluno de Dia: em cada companhia 21º, 22º… 25º, 21º…; dentro do pelotão do menor número para o maior (2101, 2102…)
#  Auxiliar ao Oficial de Dia: todos os pelotões das 5 companhias; o mais moderno de cada pelotão (2140, 2139…)
RODIZIO_PELOTAO = {
    "Aluno de Dia": {"ordem_rodizio": "pelotao", "sentido": "crescente"},
    "Auxiliar ao Oficial de Dia": {"ordem_rodizio": "pelotao", "sentido": "decrescente"},
}

# funções em que quem já foi escalado não é escalado de novo até todos cumprirem
# (a escolha manual pode liberar, e fica registrado)
NAO_REPETEM = {"Aluno de Dia", "Auxiliar ao Oficial de Dia"}

# funções que contam juntas no ciclo (quem fez uma não faz a outra até todos cumprirem)
GRUPOS = {
    "Hasteamento / Arriamento do Pavilhão Nacional": "Missões do pavilhão",
    "Auxiliar na Dobra do Pavilhão Nacional": "Missões do pavilhão",
}

LOCAIS = [("Refeitório", 1, 10), ("Anexo I", 2, 20), ("Anexo II", 1, 30), ("Material do Palanque", 1, 40)]

TEXTOS = [
    ("OBS¹", True, 10, "Um monitor, designado pelo monitor mais antigo, deverá acompanhar os alunos para retirada do material do palanque no Prédio do Comando."),
    ("OBS²", True, 11, "Ao término da faxina das salas entrar em forma com o pelotão."),
    ("PRINCIPAIS ATRIBUIÇÕES DO PELOTÃO RESPONSÁVEL PELO MATERIAL DO PALANQUE", False, 20,
     "a) montagem às 06h30min da estrutura para a realização da parada matinal;\n"
     "b) montagem às 18h20min da estrutura do material do palanque;\n"
     "c) recolhimento do material após o término do expediente.\n"
     "d) cautelar o Bumbo e tablado.\n"
     "e) distribuição das balizas."),
    ("PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA", False, 30,
     "a) Zelar pela disciplina da Companhia durante as formaturas diárias;\n"
     "b) Zelar pela guarda e conservação dos meios auxiliares utilizados nas formaturas diárias;\n"
     "c) Controlar as faltas e ausências nos Pelotões e informar ao Comandante da CIA;\n"
     "d) Coordenar e controlar o serviço de faxina e manutenção do aquartelamento;\n"
     "e) Entregar ao Comandante do Corpo de Alunos ou Comandante da CIA ou Oficial de Dia, na parada matinal, a Ficha de Controle de Alterações dos Pelotões;\n"
     "f) Registrar nos documentos inerentes ao serviço de Aluno de Dia (Livro de Partes do Aluno de Dia, Mapa de efetivo diário da CIA) todas as ocorrências havidas no seu serviço;\n"
     "h) Controlar, através de protocolo, a entrada e saída de documentações da CIA;"),
    ("ATRIBUIÇÃO DO AUXILIAR AO OFICIAL DE DIA", False, 40,
     "a) Confeccionar o Relatório Circunstancial de Ocorrência.\n"
     "b) Apresentar todas as companhias ao Oficial de Dia e repassar as demais alterações;"),
    ("PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA", False, 50,
     "a) Zelar pela disciplina do pelotão durante as instruções;\n"
     "b) Zelar pela guarda e conservação dos meios auxiliares e materiais didáticos da sala de aula (Projetor multimídia, quadro, carteiras, vídeo, aparelho de ar condicionado, caneta piloto, apagador etc.);\n"
     "c) Controlar as faltas e ausências de alunos durante as instruções, informando imediatamente as alterações ao monitor, comandante de Pelotão ou comandante do C.A;\n"
     "d) Informar ao monitor ou comandante de pelotão a falta ou ausência de instrutor tão logo tenha conhecimento, ou quando extrapolar 10 (dez) minutos do horário previsto para o início da instrução."),
]

# nome, dias, feriado, manutenção, linhas da turma, funções (nome → (horário, local)), textos
MODELOS = [
    ("Dia útil", "", False, True,
     f"{TURMA} | 6º AO 30º PELOTÕES | 06H45MIN ÀS 19H00 (CFAP)\n{TURMA} | 6º AO 30º PELOTÕES | APRESENTAÇÃO AO OFICIAL DE DIA ÀS 07H00.",
     {"Auxiliar ao Oficial de Dia": ("", ""), "Balizador": ("06H00/19H00", "ESTACIONAMENTO DO PARQUE DA CIDADE"),
      "Aluno de Dia": ("", ""), "Hasteamento / Arriamento do Pavilhão Nacional": ("", ""),
      "Auxiliar na Dobra do Pavilhão Nacional": ("", ""), "Mestre de Cerimônia / Cerimonialista": ("", "")},
     ["OBS¹", "OBS²", "PRINCIPAIS ATRIBUIÇÕES DO PELOTÃO RESPONSÁVEL PELO MATERIAL DO PALANQUE",
      "PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA", "ATRIBUIÇÃO DO AUXILIAR AO OFICIAL DE DIA",
      "PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA"]),
    ("Dia útil · Parque da Cidade (Dispositivo 3)", "0,1,2,3,4", False, True,
     f"{TURMA} | 6º AO 30º PELOTÕES | 06H45MIN ÀS 19H00 (PARQUE DA CIDADE)\n"
     f"{TURMA} | 6º AO 30º PELOTÕES | APRESENTAÇÃO AO OFICIAL DE DIA ÀS 07H00.\n"
     f"{TURMA} | DISPOSITIVO 3 DE ORGANIZAÇÃO DA TROPA | (PARQUE DA CIDADE)",
     {"Auxiliar ao Oficial de Dia": ("", ""), "Balizador": ("06H00/19H00", "ESTACIONAMENTO DO PARQUE DA CIDADE"),
      "Aluno de Dia": ("", ""), "Hasteamento / Arriamento do Pavilhão Nacional": ("", ""),
      "Auxiliar na Dobra do Pavilhão Nacional": ("", ""), "Mestre de Cerimônia / Cerimonialista": ("", "")},
     ["OBS¹", "OBS²", "PRINCIPAIS ATRIBUIÇÕES DO PELOTÃO RESPONSÁVEL PELO MATERIAL DO PALANQUE",
      "PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA", "ATRIBUIÇÃO DO AUXILIAR AO OFICIAL DE DIA",
      "PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA"]),
    ("Sábado", "5", False, True,
     f"{TURMA} | 6º AO 30º PELOTÕES | 06H45MIN ÀS 14H00 (CFAP)\n{TURMA} | 6º AO 30º PELOTÕES | APRESENTAÇÃO AO OFICIAL DE DIA ÀS 07H00.",
     {"Auxiliar ao Oficial de Dia": ("", ""), "Balizador": ("06H00/14H00", "ESTACIONAMENTO DO PARQUE DA CIDADE"),
      "Aluno de Dia": ("", ""), "Hasteamento / Arriamento do Pavilhão Nacional": ("", ""),
      "Auxiliar na Dobra do Pavilhão Nacional": ("", ""), "Mestre de Cerimônia / Cerimonialista": ("", "")},
     ["OBS¹", "OBS²", "PRINCIPAIS ATRIBUIÇÕES DO PELOTÃO RESPONSÁVEL PELO MATERIAL DO PALANQUE",
      "PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA", "ATRIBUIÇÃO DO AUXILIAR AO OFICIAL DE DIA",
      "PRINCIPAIS ATRIBUIÇÕES DO CHEFE DE TURMA"]),
    ("Domingo e feriado", "6", True, False,
     f"{TURMA} | 6º AO 30º PELOTÕES | 06H45MIN ÀS 19H00 (CFAP)",
     {"Auxiliar ao Oficial de Dia": ("", ""), "Aluno de Dia": ("", "")},
     ["PRINCIPAIS ATRIBUIÇÕES ALUNO DE DIA À CIA", "ATRIBUIÇÃO DO AUXILIAR AO OFICIAL DE DIA"]),
]

TIPOS_MATERIAL = ["Colete balístico", "Tonfa", "Algema", "Rádio HT", "Lanterna"]


class Command(BaseCommand):
    help = "Cria a estrutura padrão do CFAP (sem pessoas)."

    def handle(self, *args, **opts):
        Configuracao.atual()
        for ordem, (nome, pels) in enumerate(COMPANHIAS, start=2):
            cia, _ = Companhia.objects.get_or_create(nome=nome, defaults={"ordem": ordem})
            for n in pels:
                Pelotao.objects.get_or_create(numero=n, defaults={"companhia": cia, "turma": TURMA})

        funcoes = {}
        for nome, secao, por_cia, vagas, sob, mesmo, horario, ordem in FUNCOES:
            funcoes[nome], _ = Funcao.objects.get_or_create(nome=nome, defaults={
                "secao": secao, "por_companhia": por_cia, "vagas": vagas, "tem_sobreaviso": sob,
                "mesmo_pelotao": mesmo, "horario": horario, "ordem": ordem,
                "repeticao": "ciclo" if nome in NAO_REPETEM else "livre",
                "grupo_repeticao": GRUPOS.get(nome, ""), "ordem_rodizio": "numerica",
                "nome_documento": NOMES_DOCUMENTO.get(nome, ""),
                **RODIZIO_PELOTAO.get(nome, {}),
            })
            if nome in NOMES_DOCUMENTO and not funcoes[nome].nome_documento:
                funcoes[nome].nome_documento = NOMES_DOCUMENTO[nome]
                funcoes[nome].save(update_fields=["nome_documento"])
        for nome, pels, ordem in LOCAIS:
            LocalManutencao.objects.get_or_create(nome=nome, defaults={"pelotoes_por_dia": pels, "ordem": ordem})
        textos = {}
        for titulo, destaque, ordem, texto in TEXTOS:
            textos[titulo], _ = TextoAtribuicao.objects.get_or_create(
                titulo=titulo, defaults={"texto": texto, "destaque": destaque, "ordem": ordem}
            )
        for nome, dias, feriado, manut, linhas, itens, tits in MODELOS:
            modelo, criado = ModeloEscala.objects.get_or_create(nome=nome, defaults={
                "dias_semana": dias, "usar_em_feriados": feriado, "incluir_manutencao": manut, "linhas_turma": linhas,
            })
            if feriado and not modelo.sufixo_companhia:
                modelo.sufixo_companhia = " CFP"   # domingo: "ALUNO DE DIA DA 2ª CIA CFP"
                modelo.save(update_fields=["sufixo_companhia"])
            if criado:
                for fnome, (horario, local) in itens.items():
                    ItemModelo.objects.create(modelo=modelo, funcao=funcoes[fnome], horario=horario, local=local)
                modelo.textos.set([textos[t] for t in tits])

        for nome in TIPOS_MATERIAL:
            TipoMaterial.objects.get_or_create(nome=nome)
        call_command("criar_perfis", stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("Estrutura do CFAP pronta: companhias, pelotões, funções, modelos, manutenção e textos."))
