# Página online da escala (versão que roda no claude.ai)

`escala.html` é a página publicada em claude.ai, usada para:
- subir a lista de alunos (PDF, Word, planilha, lista colada ou um por um);
- lançar alterações (DM, fora do CFAP, licença, férias, missão…);
- gerar a Escala de Expediente e Serviço Interno e baixar o PDF no modelo oficial.

É um arquivo só, em HTML e JavaScript, sem etapa de compilação.

## Regra principal
O sistema existe para **facilitar**: toda mudança deve deixar o uso mais simples (menos passos, funciona bem
no celular, opções onde a pessoa está mexendo, textos claros). Veja "Regra principal" no CLAUDE.md.

## Navegação (Proposta A, escolhida pelo usuário)

Três botões: **Escala** (abre direto na folha oficial do dia, editável, com "Baixar PDF"), **Alterações**
(bolinha vermelha com quantos alunos têm alteração hoje) e **Mais** (Lista das escalas, Alunos, Ajustes).
No celular ficam embaixo da tela; no computador, no topo. As abas antigas (`.tabs`, dentro de `MARCACAO`) continuam
no HTML, só escondidas. Código: `navMontar`, `vMais`, `itensMenu`, `altHoje` e o CSS `.nav3`. Quem abre o link
sem login (versão pública) não vê a barra: só a escala.

## Alterações: Sistema dos Xerifes e exemplos

- No topo de **Alterações** fica o quadro **Sistema dos Xerifes** ("pronto para ligar"): o sistema já em uso, com login de
  xerifes, monitores e oficiais, que vai alimentar as alterações (faltas, DM, dispensas…). A ligação automática fica no
  sistema Python (a página do claude.ai não acessa outros sites).
- **Enviar documento de alterações** (`textoAlteracoes` + `parseAlteracoes`): PDF, Word ou planilha. Planilha com
  cabeçalho `numero | tipo | inicio | fim | detalhe` é lida por coluna. Tudo entra marcado como **exemplo** (`ex:1`).
- **Apagar as alterações de exemplo** (`apagar-exemplos`) tira só as marcadas, com confirmação.
- Cópia de teste com o seletor A/B/Atual: `prototipo-navegacao.html` (gerada por `navegar_prototipo.py`).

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
2. Em **Mais › Alunos**, use “Testar com 1.000 alunos fictícios”.
3. Gere uma escala e confira o PDF. No modo local, o botão de baixar avisa que não pode salvar; o teste de verdade é na página publicada.

## Como publicar a mudança

A página publicada fica no claude.ai. Peça ao Claude (numa sessão com este repositório) para publicar `pagina-online/escala.html` no mesmo link da página. Os dados (alunos, alterações, escalas e brasões) ficam guardados na página e não se perdem ao publicar uma versão nova.

## Baixar PDF e link público

- **Baixar PDF:** primeiro tenta o recurso de salvar do claude.ai. Se ele não existir na tela de quem abriu (app do Android, link aberto fora do claude.ai) ou recusar, a página baixa direto pelo navegador e mostra o quadro **“PDF pronto”**, com “Abrir / baixar o PDF”, “Compartilhar” e a imagem da escala (toque longo para salvar). O gerador de PDF (jsPDF) tem dois sites reserva caso o principal esteja bloqueado.
- **Link público:** quem abre o link **sem login** no claude.ai não acessa os dados salvos. Para essas pessoas a página mostra a **versão pública**, que fica guardada dentro da própria página (bloco `dados-publicos`). Ela é atualizada quando alguém com permissão de edição clica em **“Marcar como publicada”** (não há mais botão “Atualizar link público”; se o envio falhar, aparece **“Tentar de novo”**).
- **Atenção ao publicar uma versão nova do código:** a versão no ar pode ter um bloco `dados-publicos` mais recente que este arquivo. Antes de publicar, leia a versão no ar e mantenha o bloco dela, ou marque a escala como publicada de novo logo depois de publicar.
- `CABECA` e `MARCACAO`, no início do script, precisam ficar iguais ao topo do arquivo e ao conteúdo da página: a página usa os dois para se regravar.


## Botão "Escala": o documento (editar como no Excel)

A escala do dia aparece como a folha do PDF e é editada direto nela: clicar e digitar, cores do Excel,
"+ Seção abaixo" (ex.: instrução de tiro), tirar/voltar linhas, trocar aluno com dois cliques, Ctrl+Z.
O PDF sai da mesma grade (`montarGrade` → `corpoPDF`). O formato (`e.doc`) vale daqui para frente
(`docHerdado` ao gerar, `aplicarAdiante` ao salvar) ou só no dia (`doc.soDia`). `doc.textosDia`
(pelotões da manutenção escritos à mão), Oficial, Adjunto e observação valem só no dia.

### Mover partes e menu da célula
- Cada parte (Turma, Balizadores, Aluno de Dia, Missões, Manutenção, cada quadro de texto, seções acrescentadas)
  tem uma alça ⠿ à esquerda da folha: arrastar muda o lugar. A ordem fica em `doc.ordem`; partes tiradas em `doc.ocultasSec`.
- Ao selecionar uma célula aparece um menu na margem (no celular, no rodapé): apagar/inserir linha, apagar/inserir
  coluna, juntar, separar, mover para cima/baixo, inserir seção, tirar a parte, guardar, apagar seção (`edItensMenu`).

## Cópia dos dados / sistema próprio
Mais › Ajustes › "Baixar cópia dos dados (.json)" (`exportarTudo`) baixa alunos, alterações, escalas, ajustes e brasões.
É o arquivo que o sistema em Python importa (Importar › Dados da página online) para funcionar sem o Claude.

## Alterações pelo WhatsApp dos xerifes
- Botão **Alterações** › "Colar as alterações do dia": cole as mensagens copiadas direto do grupo do WhatsApp.
  Data, hora e nome de quem mandou são ignorados; aceita vários números na mesma linha, "hoje", "amanhã", "3 dias".
- Botão **Copiar modelo para os xerifes**: texto pronto com o formato para mandar no grupo.
- Mesma leitura no sistema Python (`alunos/alteracoes.py:ler_lista`).

## Trocar os alunos de teste pela lista real
- Ao subir a lista real (Mais › Alunos), aparece a opção "Tirar os N alunos de teste…" (marcada). Ela tira os alunos
  "(TESTE)" que não estão na lista, as alterações deles, e refaz as escalas **não publicadas** de hoje em diante.

## Nome do arquivo do PDF

Mesmo padrão dos arquivos assinados no gov.br: `ESCALA DE SERVICO INTERNO CFP 2026.27 - 06.12.26 (DOMINGO).pdf`
(turma tirada de Ajustes › Turma, sem acentos). Depois de assinado vira
`ESCALA_DE_SERVICO_INTERNO_CFP_2026.27_-_06.12.26_%28DOMINGO%29_assinado.pdf`. No Python: `escalas/nomes.py`.

## Conferir o dispositivo (link no PDF)

O PDF da escala continua com uma página. Nos dias com dispositivo, a faixa amarela e o aviso pequeno abaixo da moldura
("Conferir o desenho do DISPOSITIVO X: toque aqui") abrem o **PDF oficial dos dispositivos** ("DISPOSITIVOS CFP-2026"),
já na página do dispositivo do dia. Na página online: artifact **Dispositivos CFAP**
(https://claude.ai/artifact/5EyGWpKFDfmeyor7mJid9o; arquivo `pagina-online/dispositivos.html` + o PDF publicado junto,
`static/dispositivos/DISPOSITIVOS_CFP-2026.pdf`), com `#d1`, `#d2`, `#d3`. Precisa estar compartilhado por link.
O link fica em Ajustes › Dispositivo (`dispLink`; vazio = sem link).
No Python: `/dispositivos/` entrega o próprio PDF (sem login), com `#page=N`; Configuração › `disp_link_pdf` e `disp_pdf`
(trocar o PDF; em branco = o que vem em `static/dispositivos/`).
