# Painel de Ações

Um site para acompanhar ações da bolsa brasileira (B3).
Cada pessoa entra com o próprio usuário e senha e vê a própria carteira.
As cotações vêm do Yahoo Finance.

Feito com Python, Streamlit, SQLite, pandas, Plotly, bcrypt e a API da Anthropic (Claude). Roda no computador ou
publicado no Railway.

**Site publicado:** <https://painel-production-8f230613.up.railway.app>

> Os dados podem ter cerca de 15 minutos de atraso e servem só para consulta.
> Não são recomendação de investimento.

## O que o app faz

| Página | Para que serve |
|---|---|
| **Ações** | Cards, gráfico de preço, gráfico de desempenho e tabela das ações da sua carteira. Botões de período: 1 mês, 3 meses, 6 meses, no ano, 1 ano e máximo. Dá para baixar em CSV. |
| **Análise do Dia** | Botão na página "Ações": uma inteligência artificial explica, em palavras simples, a sua carteira no período escolhido. |
| **Minha carteira** | Adicionar ou remover ações. Todo mundo começa com PETR4, ITUB4 e VALE3. |
| **Minha conta** | Ver seus dados e trocar a senha. |
| **Administração** | Só para administradores: criar, redefinir senha, promover, rebaixar e excluir usuários. |

## Como abrir o app no computador

**Jeito fácil:** no Finder, abra a pasta do projeto e dê **dois cliques em `iniciar.command`**.

1. Abre uma janela preta (o Terminal). Deixe-a aberta: ela é o "motor" do app.
2. O navegador abre em **http://127.0.0.1:8501**. Se não abrir, digite esse endereço.
3. Para desligar o app, feche a janela preta.

Se o Mac perguntar se o Terminal pode acessar a pasta Documentos, clique em **OK**.

**Pelo Terminal (alternativa):** na pasta do projeto, digite `bash iniciar.command` e aperte Enter.

## Primeiro acesso (criar o administrador)

Na primeira vez não existe ninguém cadastrado. Você diz quem será o primeiro administrador
num arquivo que fica fora do código:

1. Abra a pasta do projeto no **VS Code**.
2. Na lista de arquivos à esquerda, abra a pasta `.streamlit` e clique em `secrets.toml`.
3. Preencha os quatro campos, **mantendo as aspas**:

   ```toml
   [primeiro_admin]
   nome = "Seu Nome Completo"
   usuario = "admin"
   email = "voce@exemplo.com"
   senha = "uma senha sua, com 8 caracteres ou mais"
   ```

4. Salve com `Command + S`.
5. Abra o app (ou atualize a página, se já estiver aberto) e entre com esse usuário e senha.
6. **Depois que entrar, volte ao arquivo, apague a senha** (deixe `senha = ""`) e salve.
   O app não precisa mais dela.

O nome de usuário aceita de 3 a 30 caracteres: letras sem acento, números, ponto, traço
e sublinhado.

## Como criar usuários

1. Entre como administrador e clique em **Administração**.
2. Em **Criar usuário**, preencha nome completo, nome de usuário e e-mail.
3. Aparece uma **senha temporária**. Anote e passe à pessoa: ela **não será mostrada de novo**.
4. No primeiro acesso, a pessoa é obrigada a criar uma senha nova.

**Alguém esqueceu a senha?** Em **Gerenciar um usuário**, escolha a pessoa e clique em
**Redefinir senha**. Aparece uma senha temporária nova.

Proteções: você não consegue excluir a si mesmo, e o sistema nunca fica sem administrador.

## Como testar (roteiro)

Siga na ordem. Use uma **janela anônima** do navegador (`Command + Shift + N`) para o
segundo usuário, assim os dois ficam abertos ao mesmo tempo.

| # | Faça | O que deve acontecer |
|---|---|---|
| 1 | Abra o app | Só aparece a tela de entrada |
| 2 | Tente entrar com uma senha errada | "Usuário ou senha incorretos." |
| 3 | Entre como administrador | Página "Ações" com três cards e o menu com quatro itens |
| 4 | Aperte `F5` (ou `Command + R`) | Você continua logado |
| 5 | Clique em cada período | Os gráficos e a tabela mudam |
| 6 | Passe o mouse sobre um gráfico | Aparecem a data e os valores |
| 7 | Clique em "Baixar resumo (CSV)" | Um arquivo que abre no Excel ou Numbers |
| 8 | Em "Minha carteira", adicione `WEGE3` | Aparece na lista e na página "Ações" |
| 9 | Adicione `XXXX9` | "Não encontrei a ação XXXX9" |
| 10 | Remova a `ITUB4` | Some da lista |
| 11 | Em "Administração", crie um usuário | Aparece a senha temporária |
| 12 | Na janela anônima, entre com o usuário novo | Ele é obrigado a criar uma senha |
| 13 | Depois de criar a senha | Menu **sem** "Administração" e carteira com PETR4, ITUB4 e VALE3 |
| 14 | Na janela do administrador, redefina a senha desse usuário | Na janela anônima, ao clicar em algo, ele volta para a entrada |
| 15 | Escolha você mesmo em "Gerenciar um usuário" | "Excluir" e "Rebaixar" ficam apagados |
| 16 | Feche o app (janela preta) e abra de novo | Usuários e carteiras continuam lá |
| 17 | Clique em "Sair" e aperte `F5` | Continua na tela de entrada |

## Problemas comuns

| O que aparece | O que fazer |
|---|---|
| "Falta um passo: criar o primeiro administrador" | Preencha o `secrets.toml` (veja "Primeiro acesso"), salve e atualize a página. Confira as aspas. |
| O navegador diz que não consegue acessar o site | O app está desligado. Abra o `iniciar.command` e use o endereço que aparece na janela preta. |
| `http://localhost:8501` não funciona | Use `http://127.0.0.1:8501`. É o mesmo computador; neste Mac o nome "localhost" não é reconhecido por todos os programas. |
| O endereço termina em 8502 em vez de 8501 | Já havia outra cópia do app aberta. Feche as janelas pretas antigas. |
| "Muitas tentativas erradas" | Espere 5 minutos, ou peça ao administrador para redefinir a senha. |
| Sua sessão terminou | Passaram 12 horas sem uso, ou o administrador redefiniu sua senha. Entre de novo. |
| "Não consegui buscar as cotações agora" | Confira a internet e clique em "Tentar de novo". O Yahoo às vezes fica alguns minutos sem responder. |
| "Não encontrei a ação" | Confira o código na B3 (ex.: `BBAS3`, sem `.SA`). |
| "Algo deu errado por aqui" | Atualize a página. Se continuar, envie o arquivo `dados/erros.log` para quem te ajuda. |
| `iniciar.command` não abre | No Terminal, na pasta do projeto: `bash iniciar.command` |

**O único administrador esqueceu a senha?** No Terminal, na pasta do projeto:

```bash
.venv/bin/python recuperar_admin.py
```

Digite o nome de usuário quando ele perguntar. Ele mostra uma senha temporária.

## Seus dados

- Tudo (usuários, senhas e carteiras) fica em `dados/app.db`. **Não apague a pasta `dados`.**
- Cópia de segurança: com o app desligado, copie a pasta `dados` para outro lugar.
- As senhas são guardadas embaralhadas (bcrypt). Ninguém consegue lê-las, nem você.
- Nunca envie a ninguém o `secrets.toml` nem a pasta `dados`.

## Análise do Dia (inteligência artificial)

O botão fica no canto inferior direito da página "Ações". O app calcula os números de cada
ação (preço, variação, mínima, máxima, tendência e volatilidade) e envia **só esse resumo**
e o primeiro nome da pessoa ao modelo Claude Haiku 5.5, o mais barato da Anthropic.
A mesma carteira no mesmo período reaproveita a análise por 15 minutos.
**Não é recomendação de investimento.**

- **Custo medido:** cerca de US$ 0,0013 por análise (uns 750 análises por US$ 1).
- **Mudar o jeito de escrever:** edite `instrucoes_agente.md` e publique a mudança.

### Configurar a chave

A chave começa com `sk-ant-`. Ela nunca vai para o código nem para o GitHub.

**No Railway:** serviço `painel` → **Variables** → **+ New Variable** → nome
`ANTHROPIC_API_KEY`, valor a chave → **Add** → **Deploy**.

**No computador:** abra `.streamlit/secrets.toml` no VS Code e escreva, **na primeira
linha** (antes de `[primeiro_admin]`), `ANTHROPIC_API_KEY = "a-sua-chave"`. Salve.

### Criar a própria conta na Anthropic

1. Abra <https://platform.claude.com> e crie a conta (ou entre).
2. Em **Billing** (<https://platform.claude.com/spending/billing>), compre crédito. O mínimo é US$ 5.
3. Defina um limite de gastos, para não ter surpresa.
4. Em **API keys** (<https://platform.claude.com/keys/api-keys>), clique em **Create key**.
   Copie na hora: a chave só aparece uma vez.
5. Troque o valor de `ANTHROPIC_API_KEY` no Railway e clique em **Deploy**.

### Se aparecer um aviso na janela

| Aviso | O que fazer |
|---|---|
| Falta a chave de acesso | Configure `ANTHROPIC_API_KEY` |
| A chave não foi aceita | Copie a chave de novo, sem espaços; veja se não foi apagada ou venceu |
| O crédito acabou | Compre crédito em **Billing** |
| Fora do ar ou sobrecarregada | Espere alguns minutos |

## Publicação na internet (Railway)

O site é publicado a partir do GitHub: **cada envio para a branch `main` publica a versão
nova sozinho**. Durante a troca ele fica alguns segundos fora do ar.

No Railway, o serviço precisa de:

| Item | Para quê |
|---|---|
| Repositório do GitHub conectado | De onde vem o código |
| Volume (disco permanente) em `/data` | Guarda usuários e carteiras. Sem ele o app se recusa a abrir. |
| Domínio público | O link com `https` |
| Variáveis `APP_ADMIN_NOME`, `APP_ADMIN_USUARIO`, `APP_ADMIN_EMAIL`, `APP_ADMIN_SENHA` | Criam o primeiro administrador. Depois do primeiro acesso, apague `APP_ADMIN_SENHA`. |

O modo de ligar o app está em `railpack.json` e a versão do Python em `.python-version`.
A verificação de saúde do serviço no Railway é `/_stcore/health`.

### Como publicar uma mudança

1. Rode os testes: `.venv/bin/python -m pytest testes`
2. Guarde a mudança: `git add -A` e depois `git commit -m "O que mudou"`
3. Envie: `git push`

Em cerca de 2 minutos o site mostra a versão nova.

### Comandos úteis (na pasta do projeto)

| Comando | O que faz |
|---|---|
| `railway status` | Mostra o projeto ligado a esta pasta |
| `railway logs` | Mostra o que está acontecendo no servidor |
| `railway restart` | Reinicia o site |
| `railway ssh -- python recuperar_admin.py` | Nova senha temporária para um administrador |

### Segurança: o que está feito e o que falta

- Senhas guardadas só como bcrypt; sessões, só como resumo do código.
- 5 erros seguidos bloqueiam o nome por 5 minutos; 20 erros do mesmo endereço em
  15 minutos bloqueiam o endereço.
- Conexão `https`, com o cookie marcado como `Secure`.
- Limitação conhecida: o cookie não é `HttpOnly`, porque é gravado pelo próprio navegador.
  Resolver isso exige trocar a forma de login (um proxy ou servidor próprio).

## Arquivos do projeto

- `app.py`: porta de entrada (login e menu).
- `paginas/`: as telas. `nucleo/`: as regras, o banco e a busca de cotações.
- `testes/`: testes automáticos. Para rodar:
  `.venv/bin/python -m pip install -r requirements-testes.txt` (só na primeira vez) e depois
  `.venv/bin/python -m pytest testes`
