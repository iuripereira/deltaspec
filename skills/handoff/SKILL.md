---
name: handoff
description: Use when ending or pausing a work session in a project that follows the deltaspec records — in a repo with .claude/memory/ it keeps one agora-<front> fact per open front (deleting the one that closed) and regenerates MEMORY.md and HANDOFF.md with memoria.py check and indice; without it (legacy route) it writes a per-session handoff to .claude/handoffs/HANDOFF_<topic>_<YYYY>_<MM>_<DD>.md and updates the thin HANDOFF.md index. Both routes send debts and lessons to the debts/ registry (DT-NNN files/lições) and cite the current delta status. Trigger BEFORE context is lost — end of session, before /clear or /compact, switching focus or branch, blocked awaiting a decision, or handing work to another agent/person. Triggers include "/deltaspec:handoff", "fechar a sessão", "handoff", "passar o bastão", "salvar o progresso", "vou limpar o contexto", "encerrar por hoje", optionally with the next session's focus as argument.
---

# handoff

## Overview

Fecha a sessão de trabalho **nos registros com dono** do repositório (R18/R19 do TRUTH.md do framework): a sessão vira um arquivo próprio em `.claude/handoffs/`, o índice `HANDOFF.md` aponta para ele, o que a sessão descobriu de durável vai para o registro `debts/` (arquivo `DT-NNN` em `ativos/` / lição em `licoes/`), e a delta em curso fica citada com fase e gate. O handoff é **persistente e versionado** — a próxima sessão (ou outra máquina, ou outro humano) lê o repo e continua; nada vive só na conversa. (ADR-0025; formato anterior de arquivo único: ADR-0010.)

> Inspirada na `handoff` de [mattpocock/skills](https://github.com/mattpocock/skills) (MIT); reescrita para gravar nos registros do deltaspec em vez de um brief efêmero em `/tmp`.

Argumento opcional: o **foco da próxima sessão** (`/deltaspec:handoff terminar a migração do gate`) — entra nos "Próximos passos imediatos" do handoff da sessão.

## Quando chamar, quando registrar

**Chame antes de o contexto se perder:** fim de sessão · antes de `/clear` ou `/compact` · troca de foco ou de branch · bloqueio aguardando decisão · passagem de bastão para outro agente/humano.

**Registre só sessão com progresso real** — decisão tomada, código alterado ou aprendizado durável. Pergunta pontual ou sessão só de leitura não gera arquivo; se descobriu algo durável, roteie para o `debts/` e pronto. O conteúdo é **intenção e progresso**, nunca o que a próxima sessão lê sozinha no código-fonte.

## Rotas

- **Rota memória** — o repo tem `.claude/memory/` na raiz: a sessão fecha em fatos ([ADR-0050](../../docs/adrs/ADR-0050-memoria-de-projeto-versionada.md); formato e convenções do fato na skill [`memoria`](../memoria/SKILL.md)). Valem os passos 1, 2, 5 e 6 do processo abaixo; os passos 3, 3.5 e 4 são os da seção **Rota memória (passos 3, 3.5 e 4)**.
- **Rota legada** — sem `.claude/memory/`: o processo abaixo, inteiro, como sempre foi (ADR-0025).

## Processo (na ordem — o índice fecha por último)

1. **Rotear os achados novos.** Débito, pendência ou guarda descoberto na sessão e ainda sem registro → `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py novo . --natureza <débito|pendência|guarda> --descricao "<sintoma>" --fila P·J·Pr --local "[artefato](caminho/da/raiz)" --gatilho "<quando reavaliar>" --origem "<delta/PR/sessão>"` (prosa do corpo por stdin ou `--corpo-arquivo`). O comando calcula o `DT-NNN`, escreve o arquivo e o relê antes de devolvê-lo: **campo que a natureza exige e não veio faz ele recusar**, e item inválido não fica no disco — nada de escrever frontmatter à mão. `guarda` não tem `fila`. Gramática completa em [references/debito.md](references/debito.md). **Quitação/descarte = `debito.py quitar`, não edição à mão** — item que muda para `quitado`/`descartado` quita e arquiva no mesmo commit: grave o estado final no frontmatter e rode `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py quitar . DT-NNN --como "<2-4 frases amigáveis: o que doía, o que foi feito, o que muda>" [--ticket-ref "<delta/PR>"]` — o comando injeta `encerrado: AAAA-MM-DD`, escreve `#### Como foi quitado`, troca **Ticket** por **Encerrado** e move com `git mv` para `debts/_archive/DEBT_DT-NNN-<topico>_<AAAA>_<MM>_<DD>.md`; o arquivo arquivado **nunca é podado**. O `quitar` também imprime `cite na PR: Quita DT-NNN` — leve a linha para o corpo da PR, o `ci` confere (delta-142). **Lição** (post-mortem cujo desfecho já existe — o que sobrou é DT, não lição) → `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/licao.py nova . --descricao "<a regra que fica>" --familia <kebab> --deteccao <valor> --prevencao <valor> --origem "<delta/PR/sessão>" [--gerou DT-NNN] [--reincide L-NNN] --corpo-arquivo corpo.md` — corpo com as quatro seções fixas e os valores de `--deteccao`/`--prevencao` em [references/licoes.md](references/licoes.md), dona da gramática; lição **nunca é editada** — reincidência é lição nova que cita a antiga. Depois de rotear ou quitar, **regenere os índices**: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py indice .` (o `DEBT.md` é projeção — ADR-0031) e `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/licao.py indice .` (o `LICOES.md` é projeção — ADR-0042). Projeto sem `debts/` → declare `deltaspec.registro: proprio` no `doc-profile.yaml` e o `novo` cria o registro no primeiro item; sem a declaração, a pendência segue a rota de captura da [`eu-tenho-tdah`](../eu-tenho-tdah/references/destinos-fora-de-repo.md) (registro legado: `debito.py migrar`).
2. **Cobrar a fila de dívida (aging).** Rode `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py fila .`. Havendo ao menos um item marcado `stale` na saída, apresente ao usuário — por item — as três saídas doutrinárias ([references/debito.md](references/debito.md), seção C): **agendar** (abrir a delta pelo fluxo normal de `spec-feature`), **aceitar** (com gatilho, edição do item pelo fluxo já existente) ou **descartar** (com motivo, arquivamento no mesmo commit). Sem `stale` na saída, siga sem aviso — silêncio é o caminho feliz. Projeto sem `debts/` → passo se omite.
3. **Escrever o handoff da sessão** em `.claude/handoffs/HANDOFF_<topico>_<AAAA>_<MM>_<DD>.md` (crie a pasta se não existir), a partir do template `handoff-sessao.md` da própria skill (`references/templates/`) — frontmatter (`topico`/`data`/`status`/`seq`/`veio_de`/`delta`/`resumo`) + as 8 seções; tópico em kebab-case curto que desambigua sessões do mesmo dia; seção sem dado real sai. Se houver delta em curso em `specs/NNN-*/`, cite número, fase em que parou e o veredito do último gate — em dúvida, rode `python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-feature/scripts/check_cycle.py specs/NNN-nome`. Antes de seguir, rode o gate mecânico:

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/check_handoff.py .claude/handoffs/HANDOFF_<topico>_<AAAA>_<MM>_<DD>.md
   ```

   Achado (sai 1) → reescreva o item apontado antes de prosseguir; arquivo v1 sem frontmatter faz o gate se omitir (sai 0), nada a corrigir.
3.5. **Autorrevisar os itens de julgamento** do checklist de reprovação — não mecanizáveis por regex sem uma taxa de falso positivo que erodiria a confiança no gate (mesmo raciocínio do C4/C7 do `check_cycle.py`). Reprovou algum, reescreva — não feche:

   | Reprova se | Correção |
   |---|---|
   | Um "próximo passo" descreve *o quê* sem dizer *como* | Acrescenta caminho + comando |
   | Um "próximo passo" não cabe em um turno | Quebra em dois, ou vira delta em `specs/` |
   | Caminho descartado sem evidência de execução | Ou mede, ou move para "aberto" |
   | Texto narra o que o `git diff` já mostra | Corta — handoff é intenção, não diff |
   | Conteúdo de spec/ADR/CHANGELOG copiado | Troca por caminho/ID |

4. **Atualizar o índice `HANDOFF.md`** (teto ~30 linhas): `Agora` com o estado corrente em 2–4 linhas, a sessão nova no topo de `Sessões recentes` (link + resumo de 1 linha, ~10 entradas — as antigas saem da lista, os arquivos ficam) e o campo "Atualizado em".
5. **Commitar junto do trabalho da sessão** quando houver mudança pendente (regra do CLAUDE.md: doc no mesmo change). Sessão só de leitura → commit próprio do diário é aceitável.
6. **Imprimir o prompt de retomada.** Encerre com o prompt que inicia a próxima sessão — uma linha, apontando o `HANDOFF.md` (o índice leva ao handoff mais recente):

   ```
   Leia o HANDOFF.md deste repo e continue de onde paramos.
   Foco: <primeiro item de "Próximos passos imediatos" do último handoff>.
   ```

   Workspace multi-repo → `Leia os HANDOFF.md dos repos (<repo âncora> primeiro) e continue. Foco: <próximo marco>.`

   O prompt referencia os registros, nunca os resume — o conteúdo vive no repo (regra de ouro).

## Rota memória (passos 3, 3.5 e 4)

Substituem os passos 3, 3.5 e 4 do processo quando o repo tem `.claude/memory/`. Nada vai para `.claude/handoffs/` — lá é histórico congelado, nunca podado — e `check_handoff.py` não roda.

3. **Garantir o fato de cada frente aberta.** Uma frente (delta, release, decisão pendente) = um fato `.claude/memory/agora-<frente>.md`, **atualizado no lugar** com a ferramenta Write: `description` com o estado e o próximo passo, corpo com o porquê e o caminho para retomar. Delta em curso entra com número, fase em que parou (`python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-feature/scripts/check_cycle.py --onde specs/NNN-nome`) e veredito do último gate (em dúvida, o mesmo script sem `--onde`). A frente que fechou nesta sessão tem o fato **apagado** (`git rm .claude/memory/agora-<frente>.md`). Fato vai para `.claude/memory/`, versionado — nunca para a memória local do harness nem para `/tmp`.
3.5. **Autorrevisar os fatos tocados.** Reprova se o fato narra o que o `git diff` já mostra (corte: fato é estado e porquê) ou copia spec/ADR/CHANGELOG (troque por link).
4. **Revisar o inbox, validar e regenerar as projeções.** Liste `.claude/memory/inbox/*.md`; vazio ou ausente, siga em silêncio. Havendo fato, mostre ao usuário `name` e `description` de cada um e pergunte o que aprovar. Aprovado → `python3 ${CLAUDE_PLUGIN_ROOT}/skills/memoria/scripts/memoria.py aprovar <name> .`. Recusado → apague o arquivo. Sem resposta → fica no inbox para a próxima sessão. Depois:

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/skills/memoria/scripts/memoria.py check .
   python3 ${CLAUDE_PLUGIN_ROOT}/skills/memoria/scripts/memoria.py indice .
   ```

   Achado do `check` (sai 1) → corrija o fato apontado e rode de novo antes do `indice`. Aviso de `description` parecida (não reprova) → se é a mesma frente, atualize um fato no lugar e apague o outro; se são frentes distintas, deixe a `description` dizer o que as separa. `MEMORY.md` e `HANDOFF.md` saem do `indice` — nunca à mão.

No passo 6, o foco do prompt de retomada é o próximo passo do fato `agora-*` da frente principal.

## Migração de formato legado

- **`HANDOFF.md` cheio no formato anterior** (quatro seções com entradas datadas): crie `.claude/handoffs/`, mova cada entrada datada para um arquivo por sessão (cabeçalho novo + conteúdo original — não invente Objetivo/Decisões retroativos; quando o "Atualizado em" divergir do histórico, a data que vale é a do commit no git) e reduza o índice ao formato novo. Nunca deixe os dois formatos coexistirem no mesmo repo.
- **`STATE.md` legado sem `HANDOFF.md`**: `git mv STATE.md HANDOFF.md` antes de escrever (nunca deixe os dois coexistirem), e então aplique a migração acima.
- **Repo com `HANDOFF.md` escrito à mão e sem `.claude/memory/`** (com ou sem `.claude/handoffs/`): antes do fechamento, ofereça migrar para a memória de projeto.
  - **Aceita:** rode `python3 ${CLAUDE_PLUGIN_ROOT}/skills/memoria/scripts/semear.py .`, que grava um rascunho `agora-*` por bullet do "Agora" em `.claude/memoria-semente/`. Mostre a lista; o usuário apaga o que não entra e ajusta o resto. Depois rode `semear.py . --aplicar`, que move os rascunhos para `.claude/memory/`, grava `"autoMemoryEnabled": false` no `.claude/settings.json` e regenera `MEMORY.md` e `HANDOFF.md`. Siga a rota memória. As decisões dos handoffs antigos não viram fato: ficam em `.claude/handoffs/`, congeladas.
  - **Recusada:** siga a rota legada. Não crie `.claude/memory/` à mão: o primeiro `memoria.py indice` sobrescreveria o `HANDOFF.md` escrito à mão.

## Fila de dívida e projeção para tickets (consulta avulsa, fora do fechamento de sessão)

A leitura da fila (`debito.py fila`) já roda no **passo 2** do fechamento — esta seção cobre a consulta avulsa (fora de um handoff) e a projeção para ticket, que seguem sob demanda. Regra completa em [references/debito.md](references/debito.md) — ida, volta, idempotência e degradação vivem lá; o script **não acessa a rede**, quem executa os comandos é você.

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py exportar .   # JSON canônico + dialetos
python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py diff . --externo estado.json
```

## Vista da fila de integração (consulta avulsa, delta-114)

Quem está em voo, onde (worktree), há quanto tempo, com qual PR e em que ordem integrar — vista **derivada** de git/GitHub, nunca registro. Consulta sob demanda, fora do fechamento de sessão; o passo 2 do fechamento pode citá-la ao lado da fila de dívida para dizer "o que fica em voo".

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/integracao.py .   # repo atual, ou pasta-mãe com repos filhos
```

Gramática completa — unidade, fontes, estados (dono dos limiares), ordem e contrato `--json` — em [references/integracao.md](references/integracao.md); o script importa `die`/`git` de `debito.py`.

## Arquivos da skill

A skill acumula três papéis — diário de sessão, registro de débito/lição, projeção de ticket — em seis scripts que nenhum outro texto da skill nomeava até esta lista (DT-116; fatiar a skill é caro e fica para além desta delta, mas quem move um destes arquivos precisa saber quem depende dele):

- [references/debito.md](references/debito.md) — gramática do débito/pendência/guarda; dona da regra que `debts/README.md` e o template da projeto-init espelham.
- [references/integracao.md](references/integracao.md) — gramática da vista da fila de integração (seção acima); dona dos limiares `ATIVA_DIAS`/`DEFASADA_DIAS`, espelhados no `deps.toml`.
- [references/licoes.md](references/licoes.md) — gramática da lição, com o porquê de cada campo (ADR-0042).
- [references/projecao-jira.md](references/projecao-jira.md) — contrato da projeção repo → Jira (ex-`ticket-to-jira`): Markdown sempre convertido a ADF pelo `md_para_adf.py`, templates por tipo, idempotência.
- [references/templates/handoff-sessao.md](references/templates/handoff-sessao.md) — template do handoff de sessão da rota legada (R61); a rota memória não o usa.
- [references/templates/licao.md](references/templates/licao.md) — template da lição, com exemplo preenchido e `<rationale>`.
- [scripts/debito.py](scripts/debito.py) — cadastro, fila, quitação e projeção de débito.
- [scripts/licao.py](scripts/licao.py) — cadastro, índice e cobertura de lição (`cobertura` lista gate declarado e inexistente, delta-142); importa de `debito.py` (mesmo diretório) em vez de reimplementar.
- [scripts/check_handoff.py](scripts/check_handoff.py) — gate mecânico do handoff de sessão (passo 3).
- [scripts/projecao.py](scripts/projecao.py) — projeção para ticket; importado por `debito.py` e por `tickets.py` da `spec-feature` (`sys.path` para o diretório desta skill — DT-116).
- [scripts/integracao.py](scripts/integracao.py) — vista da fila de integração; importa `die`/`git` de `debito.py` (mesmo diretório).
- [scripts/md_para_adf.py](scripts/md_para_adf.py) — conversor Markdown→ADF; `projecao.py` o importa, e o contrato dele é o [references/projecao-jira.md](references/projecao-jira.md).

## Regras de conteúdo

- **Referencie, não duplique** (regra de ouro): o que já está em spec, plan, ADR, debts/, CHANGELOG ou commit entra por caminho/ID (`DT-003`, `specs/_archive/007-*/`, `#21`), nunca copiado.
- **Segredo/PII nunca entra no diário** — nem em nenhum registro versionado (seção Segurança do CLAUDE.md).

## Erros comuns

| Erro | Correto |
|---|---|
| Gravar o fato ou o handoff fora do repo (memória local do harness, `/tmp`, gist) | O lugar é o repo, versionado: `.claude/memory/` na rota memória; `.claude/handoffs/` + índice na rota legada; `debts/` nas duas |
| Editar `HANDOFF.md` ou `MEMORY.md` à mão na rota memória | São projeção — `memoria.py indice .` (passo 4 da rota memória) |
| Deixar débito descoberto só na conversa | Rotear para DT-NNN **antes** de fechar o diário (passo 1 vem primeiro) |
| Índice virar acumulador de histórico de novo | Teto ~30 linhas; o detalhe vive no arquivo da sessão (R19) |
| Narrar no handoff o que o código já mostra | Intenção, decisões e caminhos descartados — o resto a próxima sessão lê sozinha |
| Gravar sessão sem progresso real | Pergunta pontual não gera arquivo; durável vai direto ao `debts/` |
| Quitar um DT e deixar o arquivo em `ativos/` | Encerrou = arquivou: `debito.py quitar` edita, arquiva e move no mesmo comando (a fila avisa o candidato esquecido) |
| Escrever a lição no `LICOES.md` à mão | É índice gerado — `licao.py nova` cadastra em `licoes/`, `licao.py indice` regenera |
| Duplicar conteúdo de spec/ADR/CHANGELOG no diário | Referência por caminho/ID |
| Esquecer a delta em curso | Passo 3 a cita quando existe `specs/NNN-*/` |
| Fechar sem dizer como retomar | Passo 6: imprimir o prompt de retomada preenchido com o foco real |
