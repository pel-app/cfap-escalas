"""Nome do arquivo da escala.

Fica no mesmo padrão dos arquivos assinados no gov.br que circulam no WhatsApp:
  ESCALA DE SERVICO INTERNO CFP 2026.27 - 06.12.26 (DOMINGO).pdf
  depois de assinado: ESCALA_DE_SERVICO_INTERNO_CFP_2026.27_-_06.12.26_%28DOMINGO%29_assinado.pdf
Sem acentos, para o assinador não trocar letras por códigos.
"""
import re

DIAS_ARQUIVO = ["SEGUNDA-FEIRA", "TERCA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SABADO", "DOMINGO"]


def turma_curta(data):
    """'CFP 2026/2027' (linha da turma dos modelos) -> '2026.27'. Sem turma: ano da escala e o seguinte."""
    from .models import ModeloEscala
    for texto in ModeloEscala.objects.values_list("linhas_turma", flat=True):
        m = re.search(r"(\d{4})\s*/\s*(\d{2,4})", texto or "")
        if m:
            return f"{m.group(1)}.{m.group(2)[-2:]}"
    return f"{data.year}.{str(data.year + 1)[-2:]}"


def nome_base(data):
    return f"ESCALA DE SERVICO INTERNO CFP {turma_curta(data)} - {data:%d.%m.%y} ({DIAS_ARQUIVO[data.weekday()]})"
