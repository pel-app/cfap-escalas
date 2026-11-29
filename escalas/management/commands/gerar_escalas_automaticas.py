"""Gera as escalas dos próximos dias que ainda não existem.
Agende para rodar todo dia (ex.: 00h05). Veja o README.

    python manage.py gerar_escalas_automaticas
"""

from django.core.management.base import BaseCommand

from escalas.regras import garantir_escalas


class Command(BaseCommand):
    help = "Gera as escalas que faltam de hoje até os dias de antecedência configurados."

    def handle(self, *args, **opts):
        gerados = garantir_escalas(forcar=True)
        if gerados:
            self.stdout.write(self.style.SUCCESS("Escalas geradas: " + ", ".join(f"{d:%d/%m/%Y}" for d in gerados)))
        else:
            self.stdout.write("Nenhuma escala nova: os próximos dias já estão gerados.")
