"""Cria as funções da escala, os tipos de material padrão e os perfis de acesso.
Não cria pessoas. Pode ser executado várias vezes sem duplicar nada.

    python manage.py configurar_inicial
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand

from core.models import Configuracao
from escalas.models import Funcao
from materiais.models import TipoMaterial

FUNCOES_PADRAO = [
    # (nome, vagas, ordem, sobreaviso)
    ("Aluno de Dia", 1, 10, False),
    ("Auxiliar do Aluno de Dia", 2, 20, False),
    ("Plantão de Alojamento", 3, 30, False),
    ("Sobreaviso", 2, 90, True),
]

TIPOS_MATERIAL_PADRAO = ["Colete balístico", "Tonfa", "Algema", "Rádio HT", "Lanterna"]


class Command(BaseCommand):
    help = "Cria funções da escala, tipos de material e a configuração padrão."

    def handle(self, *args, **opts):
        Configuracao.atual()
        for nome, vagas, ordem, sobreaviso in FUNCOES_PADRAO:
            Funcao.objects.get_or_create(nome=nome, defaults={"vagas": vagas, "ordem": ordem, "sobreaviso": sobreaviso})
        for nome in TIPOS_MATERIAL_PADRAO:
            TipoMaterial.objects.get_or_create(nome=nome)
        call_command("criar_perfis", stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("Funções, tipos de material e configuração prontos."))
