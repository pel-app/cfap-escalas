# Ligar o sistema do CFAP às escalas (alterações dos alunos)

As alterações dos alunos (DM, férias, licença, fora do CFAP, missão…) **são registradas pelos xerifes no
sistema do CFAP**. O sistema de escalas só **recebe** essas alterações e tira o aluno da escala sozinho.

## 1. Ativar (no servidor das escalas, uma vez)

No PythonAnywhere, em *Consoles › Bash*:

```bash
cd ~/cfap-escalas && git pull && python3.13 preparar_servidor.py atualizar
python3.13 preparar_servidor.py ligar-sistema-cfap
```

Depois toque em **Reload** na aba *Web*. O comando mostra o **endereço** e a **chave**: passe os dois para
quem cuida do sistema do CFAP (a chave é secreta, como uma senha). A partir daí a tela Alterações mostra "ligado ao sistema do CFAP" (o lançamento por
documento e à mão continua disponível).

## Antes de ligar: testar com o Sistema dos Xerifes (teste)

No site, abra **/sistema-cfap-teste/** (ex.: `https://cfapescalas.pythonanywhere.com/sistema-cfap-teste/`) e entre com
o mesmo usuário. É uma tela separada que faz o papel do sistema dos xerifes: você **sobe o documento** com as alterações
do dia (PDF, Word, planilha ou texto copiado do WhatsApp), confere o que foi lido e toca em **Enviar para a escala**.
As alterações vão sozinhas para a escala, pelo mesmo caminho que o sistema real usará: na página (aba Alterações)
e no sistema completo **/escala/** (os alunos ficam impedidos nas datas). Se o aluno ainda não estiver cadastrado no
sistema completo, mas estiver na lista de alunos da página, ele é cadastrado lá sozinho.
Lá mesmo dá para apagar uma ou todas as de teste. Depois de ligar o sistema real, essa tela some.

Documentos de um dia simulado (07/12/2026) para testar estão na pasta `simulacao/` (um PDF, um Word, uma planilha e
um texto do WhatsApp, com 19 alterações de alunos de teste).

## 2. O que o sistema do CFAP precisa fazer

Toda vez que um xerife registrar, mudar ou apagar uma alteração, mandar para o endereço:

```
POST https://SEU-ENDERECO/api/sistema-cfap/alteracoes/
Authorization: Bearer CHAVE
Content-Type: application/json

{"alteracoes": [
  {"id": "123", "numero": 1018, "tipo": "DM", "inicio": "2026-12-06", "fim": "2026-12-08",
   "detalhe": "atestado", "registrado_por": "AL 1001"}
]}
```

| Campo | O que é |
|---|---|
| `id` | identificador da alteração **lá** (obrigatório). Mandar o mesmo id de novo **atualiza**, não duplica. |
| `numero` | número do aluno (1018 = 10º pelotão). |
| `tipo` | DM, Férias, Licença, Fora do CFAP, Missão, Baixa hospitalar, Luto / núpcias (outro texto vira "Outro"). |
| `inicio`, `fim` | primeiro e último dia (2026-12-06 ou 06/12/2026). Sem `fim`, pode mandar `dias`. |
| `detalhe` | opcional. Não mandar diagnóstico. |
| `registrado_por` | opcional: quem registrou (aparece ao passar o dedo/mouse). |
| `cancelada` | `true` para apagar aqui uma alteração que foi apagada lá. |

Opcional: mandar `"completo": true` com **todas** as alterações valendo; as que vieram de lá e não estiverem
na lista são apagadas aqui (bom para sincronizar uma vez por hora, por exemplo).

Resposta: `{"ok": true, "novas": 1, "atualizadas": 0, "apagadas": 0}`. Chave errada → 401; dado errado → 400
com o motivo. `GET` no mesmo endereço (com a chave) só confere se a ligação está certa.

Exemplo para testar no terminal:

```bash
curl -X POST https://SEU-ENDERECO/api/sistema-cfap/alteracoes/ \
  -H "Authorization: Bearer CHAVE" -H "Content-Type: application/json" \
  -d '{"alteracoes":[{"id":"teste-1","numero":1018,"tipo":"DM","inicio":"2026-12-06","dias":3}]}'
```

## Regras que continuam valendo

O aluno fica fora da escala do início ao último dia **e mais um dia** (dia a mais); depois entra na frente para
cumprir o serviço que perdeu. Se ele já estava escalado, o Início mostra o aviso e o botão Trocar.

Código: `pagina/sistema_cfap.py` (testes em `pagina/tests.py`, `SistemaCfapTest`).
