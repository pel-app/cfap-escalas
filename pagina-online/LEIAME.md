# Página online da escala (versão que roda no claude.ai)

`escala.html` é a página publicada em claude.ai, usada para:
- subir a lista de alunos (PDF, Word, planilha, lista colada ou um por um);
- lançar alterações (DM, fora do CFAP, licença, férias, missão…);
- gerar a Escala de Expediente e Serviço Interno e baixar o PDF no modelo oficial.

É um arquivo só, em HTML e JavaScript, sem etapa de compilação.

## Onde mexer

| O que mudar | Onde, dentro de `escala.html` |
|---|---|
| Funções da escala, vagas e regra de não repetir | `const FUNCOES = {…}` |
| Modelos por dia (Dia útil, Sábado, Domingo), linhas da turma e horários | `const MODELOS = {…}` |
| Textos das atribuições e OBS | `const TXT = {…}` |
| Locais de manutenção | `const LOCAIS = […]` |
| Tipos de alteração (DM, fora do CFAP…) | `const TIPOS_IMP = […]` |
| Como a escala é gerada (ordem numérica, sobreaviso, bloqueios) | funções `gerarEscala`, `escolherCiclo`, `escolherBloco`, `elegivel` |
| Motivo de “não pode ser escalado” | função `motivo` |
| Layout e cores do PDF | função `montarPDF` (as cores foram medidas no PDF oficial assinado) |

## Como testar uma mudança

1. Abra `escala.html` no navegador (Chrome ou Edge). Fora do claude.ai a página funciona em “modo local”: tudo funciona, mas nada fica salvo.
2. Em **Alunos**, use “Testar com 1.000 alunos fictícios”.
3. Gere uma escala e confira o PDF. No modo local, o botão de baixar avisa que não pode salvar; o teste de verdade é na página publicada.

## Como publicar a mudança

A página publicada fica no claude.ai. Peça ao Claude (numa sessão com este repositório) para publicar `pagina-online/escala.html` no mesmo link da página. Os dados (alunos, alterações, escalas e brasões) ficam guardados na página e não se perdem ao publicar uma versão nova.
