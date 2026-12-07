# Página online da escala (versão que roda no claude.ai)

`escala.html` é a página publicada em claude.ai, usada para:
- subir a lista de alunos (PDF, Word, planilha, lista colada ou um por um);
- lançar alterações (DM, fora do CFAP, licença, férias, missão…);
- gerar a Escala de Expediente e Serviço Interno e baixar o PDF no modelo oficial.

É um arquivo só, em HTML e JavaScript, sem etapa de compilação.

## Regra principal
O sistema existe para **facilitar**: toda mudança deve deixar o uso mais simples (menos passos, funciona bem
no celular, opções onde a pessoa está mexendo, textos claros). Veja "Regra principal" no CLAUDE.md.

## Navegação e Início (painel)

- A página **sempre abre no Início** (`vInicio`, CSS `.db-*`), só com o que ajuda a ver rápido (mistura das ideias A+B+C
  escolhida pelo usuário):
  1. números: **Efetivo hoje** (ativos − com alteração hoje), **Alterações hoje** (soma de todas as alterações ativas no
     efetivo e quantas começaram hoje; sem conta por tipo: os tipos vêm do sistema do CFAP), **Oficiais** (Oficial de Dia e Adjunto presentes/total, com os nomes)
     e **Monitores** (presentes/total). "Voltam amanhã" saiu a pedido do usuário;
  2. **Precisa de atenção** (avisos com botão): escala não gerada nos próximos dias, alunos com alteração escalados
     (agrupados por dia), escala de amanhã em rascunho, dias sem Oficial de Dia ou sem monitores;
     ao lado, gráfico das alterações nos últimos 14 dias e por tipo;
  3. (o quadro **Oficiais e monitores · hoje** foi tirado a pedido do usuário; os números Oficiais/Monitores abrem `#servico`.
     Faltou/substituído continua em `cfap/servico` → `ocorr[data][nome]`, vindo do arquivo do sistema do CFAP);
  4. **Semana**: 7 dias com situação, Oficial de Dia, monitores, dispositivo, **Afastamentos** (alteração começa no dia)
     e **Retornos** (alteração terminou na véspera). Tocar no dia abre a escala;
  5. **Companhias**: no CFAP/total, com alteração e o **Aluno de Dia de hoje**. Tocar em qualquer parte do cartão abre a
     **tela própria da companhia** (`#companhia`, `vCompanhia`; botão "‹ Início" e botões para trocar de companhia; lembra a
     última aberta): números da companhia, **pelotões** (efetivo, com alteração, Aluno de Dia, **xerife de hoje**) e o
     **registro de xerifes** (dias anteriores).
     Xerifes em `cfap/xerifes` → `dias[data][pelotão] = nº do aluno` (registro começou em 06/12/2026; depois virá do
     sistema do CFAP onde os xerifes lançam as alterações).
  A escala de hoje não aparece no Início (pedido do usuário). Sem faixa "Sistema do CFAP" e sem o rodapé.
  - Topo azul ("Painel do CFAP") só com uma bolinha verde pulsando (dá a ideia de que atualiza sozinho), sem texto nem hora.
- **Computador:** todas as abas no topo (Início, Escala, Alterações, Servidores do serviço interno, Alunos). **Lista das escalas** (`#escala`) virou "📅 Todas as escalas", numa linha própria logo abaixo da data na aba Escala (`.esc-atalhos`, junto com "⚙ Configurações da escala"; no celular só "Configurações"), igual com ou sem escala gerada (com "‹ Voltar para a escala"); saiu do Mais. **Configurações do sistema** (`#sistema-cfg`, `vSistemaCfg`) é um botão ⚙ no canto direito da faixa azul do topo (`#cfg-sis`, criado em `navMontar` dentro de `.top`; sobe junto com a faixa ao rolar, não fica fixo; celular: só o ícone; destacado quando aberto) e tem a cópia dos dados e apagar alunos/escalas, que saíram das Configurações da escala. As configurações (antiga aba Ajustes, `#ajustes`) ficam no botão **⚙ Configurações da escala** dentro da aba Escala.
  **Celular:** barra embaixo com Início, Escala, Alterações e Mais (o resto fica no Mais). CSS `.so-pc`/`.so-cel` em `.nav3`.
- Quem abre o link sem login (versão pública) não vê a barra: só a escala.

## Cores (iguais no claude.ai e no site)

- As cores do brasão do CFAP (azul #0b1f7e, vermelho #d0101b, dourado #f2c921) e o brasão no topo ficam **dentro da
  própria página** (final do `<style id="estilo">`). Assim o artefato e o site do sistema Python ficam iguais.
  Mudou as cores? Mude aqui e também em `static/pagina/tema-cfap.css` (usado pelas telas antigas do sistema).

## Servidores do serviço interno (antiga "Monitores e oficiais"; `#servico`)

- Aba **Servidores do serviço interno** (`vServico`): envia o documento (PDF, Word, planilha) da escala dos **oficiais**
  (Oficial de Dia e Adjunto) e dos **monitores**; a página lê datas e nomes com posto/graduação (`parseServico`),
  mostra para conferir/corrigir e guarda em `cfap/servico` (`{oficiais:{data:{oficial,adjunto}}, monitores:{data:[nomes]}, docs}`).
- O Oficial de Dia e o Adjunto entram sozinhos no documento da escala quando o campo da escala está vazio (`servDia`).
- **Lista dos oficiais** (`cfap/servico.listaOf`, no lugar do antigo quadro "Escala dos oficiais"): igual à dos monitores
  (mesmo código, `LISTAS` + `data-l`/`data-mon-arq`/`data-mon-form` com a chave da lista). O usuário só sobe a LISTA; quem é
  Oficial de Dia em cada dia vai ser um rodízio (regra a combinar). Os dados antigos `oficiais` por dia continuam valendo no
  documento (`servDia`), mas não há mais tela para lançá-los; o Início avisa "Lista dos oficiais não enviada".
- **Rodízio** (abaixo de cada lista, "⚙ Rodízio do Oficial de Dia" / "⚙ Rodízio dos monitores"; `cfap/servico.rodizio`
  `{of:{modo,inicio,primeiro,dias,adjunto}, mon:{modo,inicio,primeiro,dias,porDia,gradeInicio}}`, funções `rodCfg`,
  `rodPasso`, `rodOficial`, `rodMonitores`). Oficial e Adjunto: um por dia na ordem da sua lista (ou "não usar") — `rodUm(q,d)`.
  O **Adjunto tem lista própria** (`cfap/servico.listaAdj`, "Lista dos adjuntos", pedido do usuário) e rodízio próprio
  (`rodizio.adj`); `ROD_KEY` liga of/adj/mon às listas. Monitores: ordem da lista com N por dia, por grade (A/B
  alternando) ou não usar. Em quais dias: todos / só úteis / só sáb e dom. Sem "A partir de" escolhido, vale o dia em que
  a lista foi enviada (não anda sozinho). `servDia` usa o rodízio quando não há nada lançado à mão para o dia; o que se
  muda no documento da escala vale mais. Regras provisórias: ajustar quando o usuário explicar o rodízio real.
- **Lista dos monitores** (no lugar do antigo quadro "Escala dos monitores"): o usuário envia um documento com a LISTA
  (não a escala). `parseMonitores` lê um nome por linha (tira numeração, matrícula, telefone, cabeçalhos; guarda "GRADE A/B"
  se vier), mostra para conferir; com lista já guardada oferece "Trocar a lista" ou "Juntar". Também: acrescentar à mão,
  apagar um (✕) e "Apagar a lista toda" (com confirmação). Fica em `cfap/servico.lista` (`[{nome, grade}]`) e
  `docs.lista`. A escala dos monitores (grade A/B) vai ser gerada a partir desta lista — regra ainda a combinar com o usuário.
  O Início avisa "Lista dos monitores não enviada" enquanto estiver vazia.
- Alunos, FP e alterações vão vir do **sistema do CFAP** (login de xerifes, monitores, oficiais); a aba Alterações mostra
  isso e deixa o lançamento por documento/à mão como provisório.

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
Configurações do sistema › "Baixar cópia dos dados (.json)" (`exportarTudo`) baixa alunos, alterações, escalas, ajustes e brasões.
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
(turma tirada de Configurações › Turma, sem acentos). Depois de assinado vira
`ESCALA_DE_SERVICO_INTERNO_CFP_2026.27_-_06.12.26_%28DOMINGO%29_assinado.pdf`. No Python: `escalas/nomes.py`.

## Conferir o dispositivo

Retirado a pedido do usuário (06/12/2026): o PDF da escala sai sem o “CONFERIR” e sem link. Não recoloque sem ele pedir.

## Alterações vindas do sistema do CFAP

As alterações são registradas pelos xerifes no sistema do CFAP e chegam pelo sistema Python
(`/api/sistema-cfap/alteracoes/`, ver `LIGAR-SISTEMA-CFAP.md`). Na página: `ligadoCfap()` (lê `CFAP_PONTE.sistemaCfap`)
só esconde o botão do sistema de teste; o lançamento aqui (documento e à mão, seção "Lançar alterações aqui")
fica sempre disponível, a pedido do usuário. `doSistema(i)` (`origem:"sistema"`) mostra a etiqueta
"sistema do CFAP" e tira os botões Voltou hoje/Apagar dessas alterações. No claude.ai não há ligação (continua o provisório).

## Simulador do sistema do CFAP (teste)

`pagina-online/simulador-sistema-cfap.html`, publicado em https://claude.ai/artifact/JwTnteUCy3Pzrn7kXxtGzP
("Sistema do CFAP (teste)"). Faz o papel do sistema onde os xerifes lançam: "Simular o dia" preenche xerife de cada
pelotão, alterações (DM, fora do CFAP, missão…), oficial/adjunto, monitores e quem faltou/foi substituído; dá para lançar e
cancelar à mão. Guarda o estado só no navegador (localStorage `cfap-simulador`). "Baixar arquivo para as Escalas" gera
`sistema-cfap-AAAA-MM-DD.json` (formato `sistema-cfap`, versão 1: `data`, `alteracoes[{id,numero,tipo,inicio,fim,detalhe,
registrado_por,cancelada}]`, `xerifes{pel:n}`, `oficiais{oficial,adjunto}`, `monitores[]`, `ocorrencias[{nome,situacao,por}]`).
Numeração padrão = alunos de teste (40 por pelotão, 601…3040); aceita a cópia dos dados das Escalas para usar a lista real.

**Teste automático:** fica **fora** desta página, no site: `https://<site>/sistema-cfap-teste/` (`pagina/sistema_teste.py`,
template `templates/pagina/sistema_teste.html`). Grava com `sistema_cfap.aplicar` (origem "sistema", id `sis-teste-…`) e a
página vê sozinha (a ponte busca o que mudou). Um artifact do claude.ai não pode mandar dados ao site: o claude.ai bloqueia
(`connect-src 'self'`). A tela `#sistema` e o item 🧪 do menu foram tirados da página. Documento de alterações (`#alt-arq`) entra como alteração real (sem "exemplo").

## Seções que abrem e fecham (aba Alterações)

Cada opção da aba Alterações é um `<details class="panel sec" data-sec="…">` criado por `secAbre(id, título, extra, aberta)`:
Subir documento, Lançar uma alteração e Colar as alterações do dia. "Indisponíveis no dia" e "Todas as alterações"
ficam sempre abertas (pedido do usuário). O que a pessoa abre/fecha fica guardado no aparelho (`localStorage` "cfap-secoes"; sem ele, vale o padrão).
Para usar em outra aba, é só trocar `<section class="panel"><h2>…</h2>` por `${secAbre(...)}` e fechar com `</details>`.
