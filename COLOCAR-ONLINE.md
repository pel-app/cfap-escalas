# Colocar o sistema online (grátis), sem o Claude

Depois destes passos o sistema fica num endereço próprio, por exemplo **https://cfapescalas.pythonanywhere.com**,
e abre em **qualquer celular (Android ou iPhone) e qualquer computador**, pelo navegador ou como app na tela inicial.
Ele não depende do Claude nem do claude.ai. O Claude serve só para criar e mudar o sistema.

Usamos o **PythonAnywhere**, que tem um plano gratuito para sempre. Leva uns 20 minutos, uma vez só.
Faça pelo computador.

---

## 1. Criar a conta (grátis)

1. Entre em **https://www.pythonanywhere.com** e clique em **Pricing & signup** → **Create a Beginner account**.
2. Escolha o **nome de usuário** com cuidado: ele vira o endereço do sistema.
   Ex.: usuário `cfapescalas` → endereço `https://cfapescalas.pythonanywhere.com`.
3. Confirme o e-mail.

## 2. Baixar o sistema e preparar (copiar e colar)

1. No painel do PythonAnywhere, clique em **Consoles** → **Bash**. Abre uma tela preta.
2. Cole estas duas linhas (uma de cada vez, apertando Enter):

   ```
   git clone https://github.com/pel-app/cfap-escalas.git
   cd cfap-escalas && python3.13 preparar_servidor.py
   ```

   Se aparecer "python3.13: command not found", troque por `python3.12` (aqui e no passo 3, escolha a mesma versão).
3. Espere (uns 5 minutos). No fim ele pede o **usuário administrador**: escolha um nome, o e-mail pode
   ficar em branco, e uma senha forte. **Guarde essa senha.**
4. Ele mostra um quadro **PRONTO** com os caminhos. Deixe essa aba aberta: vai copiar dali.

## 3. Ligar o site

1. Abra a aba **Web** (no menu de cima) → **Add a new web app** → **Next** →
   **Manual configuration** (não escolha "Django") → **Python 3.13** (a mesma versão do passo 2) → **Next**.
2. Na página que aparece, preencha com o que o quadro **PRONTO** mostrou:
   - **Source code**: o caminho da pasta (ex.: `/home/cfapescalas/cfap-escalas`).
   - **Virtualenv**: o caminho do virtualenv (ex.: `/home/cfapescalas/.venvs/cfap`).
   - **WSGI configuration file**: clique no link, **apague tudo** e cole as 3 linhas do quadro. Clique em **Save**.
   - **Static files**: adicione as duas linhas do quadro (`/static/` e `/arquivos/`).
   - **Force HTTPS**: ligue (**Enabled**).
3. Clique no botão verde **Reload**.
4. Abra o endereço (ex.: `https://cfapescalas.pythonanywhere.com`) e entre com o administrador.

## 4. Trazer os dados da página do claude.ai

O endereço do site abre **a mesma página da escala** do claude.ai (com as cores do brasão do CFAP),
guardando os dados no próprio site. Na primeira vez, aparece um aviso **"Ainda não há dados aqui"**:

1. Na página "Escalas CFAP" do claude.ai: **Ajustes** → **Baixar cópia dos dados (.json)**.
2. No site novo, no aviso: **Escolher o arquivo** → escolha o `cfap-dados-….json` baixado. Pronto.

Vêm os alunos, as alterações, as escalas já geradas (o rodízio continua de onde parou), os ajustes e os brasões.
O link público (sem login) fica em `/publico/` e é atualizado ao tocar **Marcar como publicada**.
O sistema completo (monitores, material, relatórios, acessos) continua em `/painel/`.

Depois crie os usuários de cada pessoa em **Acessos** / **Cadastros**.

## 5. Instalar como app (cada pessoa, no próprio aparelho)

- **Android (Chrome):** abra o endereço → menu **⋮** → **Instalar app** (ou **Adicionar à tela inicial**).
- **iPhone/iPad (Safari):** abra o endereço → botão **Compartilhar** (quadrado com seta) → **Adicionar à Tela de Início**.
- **Computador (Chrome/Edge):** abra o endereço → ícone de instalar na barra de endereço (ou menu → **Instalar Escalas CFAP**).

Fica um ícone com o brasão, abre em tela cheia como um aplicativo. Sem internet, as telas já abertas
continuam aparecendo para consulta; para gerar ou editar precisa de internet.

---

## Manter funcionando

- **Uma vez por mês** entre na aba **Web** e clique no botão amarelo
  **Run until 1 month from today** (uma semana antes do prazo chega um e-mail lembrando). É só isso (sem isso o site gratuito pausa; os dados não se perdem).
- A escala do dia é gerada sozinha quando alguém abre o **Painel** ou a **Escala**.
- **Cópia de segurança:** aba **Files** → pasta `cfap-dados` → baixe o arquivo `db.sqlite3` de vez em quando
  (ele tem tudo: alunos, escalas, alterações). Os brasões ficam em `cfap-dados/arquivos`.

## Atualizar quando o sistema for mudado (pelo Claude ou por alguém)

No console **Bash** do PythonAnywhere:

```
cd cfap-escalas && git pull && python3.13 preparar_servidor.py atualizar
```

Os dados não são apagados (ficam em `cfap-dados`, fora da pasta do código).

## Outras opções

- **Um computador do CFAP** (sem internet, só na rede local): veja "Instalar num computador" no README.
- **Endereço próprio** (ex.: escalas.cfap.com.br): o PythonAnywhere permite no plano pago; o sistema já está pronto
  (defina `CFAP_DOMINIO` antes de rodar `preparar_servidor.py`).
