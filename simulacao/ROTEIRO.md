# Simulação de um dia no CFAP (07/12/2026) — documentos de TESTE (nomes fictícios)

No site (ex.: https://cfapescalas.pythonanywhere.com), entrando com seu usuário:

1. **Alunos** (página inicial › Alunos › Enviar documento): `8-lista-alunos-1000.pdf` → Salvar alunos marcados.
2. **Servidores do serviço interno** (página inicial):
   - Lista dos oficiais → Enviar lista: `5-lista-oficiais.pdf` → Guardar;
   - Lista dos adjuntos → Enviar lista: `6-lista-adjuntos.pdf` → Guardar;
   - Lista dos monitores → Enviar lista: `7-lista-monitores.pdf` → Guardar.
3. **Sistema dos Xerifes (teste)** (`/sistema-cfap-teste/`, ou o app Xerifes do GitHub pelo botão “Abrir o app Xerifes”): envie um por vez `1-…pdf`, `2-…docx`, `3-…xlsx`,
   `4-…txt` → Ler documento → Enviar para a escala (19 alterações).
4. Abra **/escala/**: os 1.000 alunos já estão lá, a escala do dia sai com Oficial de Dia e Adjunto do rodízio
   (07/12 = 1º da lista de cada um) e nenhum aluno com alteração é escalado.

Depois do teste, para usar a lista real: suba a lista real de alunos (troca a de teste; quem sair da lista fica
inativo no /escala/), as listas reais dos servidores (Trocar a lista) e apague as alterações de teste no
Sistema dos Xerifes (“Apagar todas as de teste”).
