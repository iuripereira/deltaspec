# CLAUDE.md

> This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**deltaspec** — plugin do Claude Code com as skills do framework: Spec-Driven Development por delta specs, com gates determinísticos. Stack: Markdown (skills) + Python 3.11+ (scripts de gate) + GitHub Actions. Idioma do projeto: **PT-BR**.

> **Layout.** As skills vivem em `skills/<nome>/`, o agente do eixo Spec do review em `agents/spec-reviewer.md`, o manifesto em `.claude-plugin/plugin.json`, e todos são invocados sob o namespace `deltaspec:` (o agente, como `deltaspec:spec-reviewer`). Script do framework é referenciado por `${CLAUDE_PLUGIN_ROOT}`, nunca por caminho absoluto de máquina — o job `ci` reprova o PR que introduzir um.

## Princípios inegociáveis

- **Fonte canônica única (regra de ouro):** cada informação tem **um** dono canônico. Referencie, não duplique. Valor concreto (número, regra, tipo) vive no arquivo dono; todo o resto linka. Quando a duplicação for inevitável, **documente-a** com instrução de manter em sincronia.
- **Parar e perguntar em ambiguidade:** o PRD/spec é soberano sobre regras de negócio. Se algo for ambíguo, **pare e pergunte** — não invente regra.
- **Débito honesto:** valores hardcoded, duplicações e anti-padrões conhecidos são **documentados** (com "quando/como corrigir"), nunca escondidos.
- **Idioma:** documentação e mensagens de commit em **PT-BR** salvo indicação contrária. Identificadores e comentários dos scripts também em PT-BR — é o padrão já vigente em `check_cycle.py` e `validate_integrity.py`; não misture idiomas dentro de um script.
- **Atualize a doc no mesmo change:** toda mudança relevante de comportamento atualiza a doc mais próxima (e o fato `agora-*` em `.claude/memory/`, regenerando a projeção com `memoria.py indice`) no mesmo commit, para que sempre reflita a realidade.

## Versionamento, Changelog e Commits (tríade de release)

- **SemVer 2.0.0** — versões `MAJOR.MINOR.PATCH`. **A tag git `vX.Y.Z` é a fonte da verdade da versão**; o `.claude-plugin/plugin.json` é **espelho** dela (duplicação documentada no `deps.toml`), vigiado pelo job `ci` (`versao_manifesto.py` reprova manifesto atrás da maior tag). O PR de archive que corta a tag bumpa o `plugin.json` no mesmo commit.
- **Keep a Changelog 1.0.0** — toda mudança notável entra em `CHANGELOG.md` (na raiz), primeiro sob `## [Não lançado]`, agrupada em `Adicionado / Mudado / Corrigido / Removido / Obsoleto / Segurança`. No release, `montar_changelog.py --liberar X.Y.Z` renomeia `[Não lançado]` → `## [X.Y.Z] - AAAA-MM-DD`, abre um `[Não lançado]` novo e escreve o rodapé de compare (é o que `/deltaspec:criar-release` chama).
- **A entrada é uma linha e o PR conta a história** — bullet de uma frase, no máximo 200 caracteres, terminando com a referência do PR (`(#227)`; vários no mesmo parêntese). A narrativa — porquê, medição, renúncia, `delta-NNN`, `DT-NNN`, `Rn` — **fica fora**: o dono é o PR, a delta arquivada e a ADR ([ADR-0035](docs/adrs/ADR-0035-changelog-lancado-e-projecao-reescrevivel.md)). Quebra de compatibilidade leva `**BREAKING**` no início. O rodapé traz um link de comparação por versão. Reprovado pelo `check_changelog.py` no job `ci`.
- **Conventional Commits 1.0.0** — `tipo(escopo): descrição`. Tipos: `feat fix docs refactor chore ci test style perf build revert`. Breaking via `!` ou rodapé `BREAKING CHANGE:`. Escopo = nome da skill (`feat(spec-feature):`, `fix(projeto-init):`); artefatos do ciclo usam o escopo da delta (`feat(001-plugin):`, `docs(006-notacao-delta):`).
- **Correlação commit → bump:** `fix` = PATCH · `feat` = MINOR · `!`/`BREAKING CHANGE` = MAJOR. O maior vence. **A tag corta no merge que conclui a delta — normalmente o PR de archive, porque o "pronto" inclui o archive — e quem a cria é `/deltaspec:release`, nunca a mão.** Este repo é o perfil com `develop` desde a v1.59.0 ([ADR-0048](docs/adrs/ADR-0048-deltaspec-no-perfil-com-develop.md)): `/deltaspec:criar-release X.Y.Z` corta `release/X.Y.Z` da `develop`, a PR de release entra na `main` por merge commit, e a `release` taggeia no merge e faz a sync `main→develop` por `sync/X.Y.Z`. PRs de documentação fora do ciclo não geram tag.
- **Release publicado = processo e README revisados:** o mesmo change que corta a tag confere se o `README.md` (e o espelho `README.en.md`, sincronizado junto) ainda descrevem o processo real — comandos, etapas, contagens (skills, checagens). O README **não materializa a versão corrente**: a tag é a fonte; linke a página de tags. (Regra pedida pelo Iuri em 2026-08-04, quando o README foi pego anunciando `v1.3.0` com o repo na `v1.10.1`.)
- **Tag cortada = Release publicada:** depois que a PR de release fica verde, o Iuri roda `/deltaspec:release`, e ela mergeia, cria tag e Release numa chamada (`gh release create --target <sha do merge>` com a seção correspondente do CHANGELOG) e, neste repo, roda o `publica-dist.sh`; se parar no meio, rodar de novo retoma do primeiro passo que falta. A Release do GitHub é **projeção** da tag (a tag continua a fonte), mas é a vitrine que o visitante lê — sem ela a página anuncia versão velha como "Latest" (decisão do Iuri em 2026-08-04, DT-030; disciplina monitorada pelo DT-031).
- **Valide no CI:** o job `commits` reprova PR com commits fora do padrão.

## Fluxo de trabalho Git

- **`main` e `develop` protegidas, `main` sempre lançável.** Merge só via PR com checks verdes (`ci` + `commits`) — imposta pelos rulesets `sdd-protect-main` (só merge commit; `ci` + `commits` + `release-check`) e `sdd-protect-develop` (`ci` + `commits`), sem liberação para admin ([ADR-0048](docs/adrs/ADR-0048-deltaspec-no-perfil-com-develop.md)).
- **Branch por escopo:** `tipo/descrição-curta` em kebab-case (`feat/check-cycle`, `docs/projeto-init`). **1 sessão = 1 branch — não misture escopos.** Surgiu trabalho de outro escopo? É outra branch. Delta do ciclo usa `tipo/NNN-nome`.
- **`git pull` antes de ramificar/alterar.** Em checkout compartilhado, isole em `git worktree`.
- **Nunca trabalhe em `~/.claude/plugins/marketplaces/`.** O harness serve o plugin desse diretório e o **re-clona (shallow) a cada `/plugin update`**: branch, commit não pushado e arquivo não rastreado somem sem aviso, e a reflog fica só com `clone`, sem `ORIG_HEAD` para resgatar. Pior, sendo raso, o C4 e o C7 se omitem — a delta perde justamente a proteção contra perda de requisito. Use clone próprio ou `git worktree`; o **C14** acusa.
- **Fim de etapa = commit + PR.** Uma branch por etapa; não acumule etapas num único PR. **PR > 500 linhas é anti-padrão.**
- **Merge por squash na `develop`** — a PR de escopo nasce da `develop` e volta a ela por squash: 1 commit por PR, mensagem em Conventional Commits. `release/*`, `hotfix/*` e `sync/*` entram por **merge commit** (ADR-0045); squash delas recria o 83/76, e na `main` o `sdd-protect-main` só aceita merge commit (ADR-0048). Pela CLI, `gh pr merge N --squash --subject "<título da PR> (#N)"`; o job `commits` também roda no push da `develop` e reprova o subject que escapar (DT-273).
- **PR aberto é PR vivo.** Título e descrição valem para o que está na branch **agora**. Commit que amplia o escopo → releia os dois **antes de pedir revisão ou mergear** (não a cada push). Com mais de um commit, o squash leva o **título do PR** para a `develop` — título velho fica no histórico; descrição velha engana quem revisa. As mensagens de commit sobrevivem (`COMMIT_MESSAGES`).
- **Higiene pós-merge:** apague a branch mergeada local (`git branch -d`) e remota (`git push origin --delete` + `git fetch --prune`). **Nunca apague a `main` nem a `develop`.**
- Cuidado com `[skip ci]`: alguns provedores (Cloudflare Pages/Workers) honram e pulam o build.

### Assinatura de commit

- Commits gerados com apoio do Claude levam rodapé `Co-Authored-By: Claude <noreply@anthropic.com>`.
- Em PRs, registrar o modelo real (ex.: "Claude Opus 4.x") e um split honesto `<XX>% AI / <YY>% Human` que reflita de fato o balanço de contribuição.

## Documentação (Spec-Driven Development)

- **ADRs** (`docs/adrs/ADR-NNNN-titulo.md`) — formato Nygard (Context / Decision / Consequences), numeração de 4 dígitos. **Imutáveis após `Accepted`**: mudou a decisão? crie uma nova ADR com `Supersedes ADR-XXXX` e marque a antiga `Superseded by`. Crie ADR quando a **renúncia de uma alternativa** precisa registrar o *porquê*.
- **IDs estáveis e citáveis** — `Rn`/`RNFn` no TRUTH (particionado desde a delta-055: `specs/TRUTH.md` é **índice enxuto** e os requisitos vivem em `specs/truth/<dominio>.md`, um heading por requisito — ADR-0034), `delta-NNN` por delta, `ADR-NNNN`. São referenciados em vários arquivos: mantenha-os estáveis.
- **Memória de projeto** (`.claude/memory/`, [ADR-0050](docs/adrs/ADR-0050-memoria-de-projeto-versionada.md)) — um arquivo por fato; o hook `SessionStart` (`memoria.py injetar`) injeta o índice na abertura, e **você grava o fato com a ferramenta Write em `.claude/memory/<name>.md` no momento em que ele nasce — não no fim da sessão**. `MEMORY.md` e `HANDOFF.md` são **projeções geradas** (`memoria.py indice`, nunca à mão); `autoMemoryEnabled: false` no `.claude/settings.json` desliga a memória nativa global deste repo. Um fato `agora-<frente>` por frente aberta, atualizado no lugar e apagado quando a frente fecha. Fato `user`/`feedback` nasce em `.claude/memory/inbox/` e só entra no índice por `memoria.py aprovar <name>`; o hook `Stop` (`parada.py`) cobra o fato uma vez por sessão quando ela mexeu no repo sem gravar nenhum. Fronteira: decisão com renúncia → ADR; débito/lição → `debts/`; requisito → delta (formato e convenções na skill `memoria`). `.claude/handoffs/` é histórico congelado (nunca podado). Em conflito de merge na memória, regenere o índice.
- **`debts/`** — registro canônico de débito, pendências e lições, **um arquivo por item** (ADR-0030): ativo em `debts/ativos/DEBT_DT-NNN-<topico>.md` (frontmatter com `id`/`natureza`/`estado`/`fila`/`descricao`/`aberto`). Cadastro é `debito.py novo`, nunca edição à mão: o comando calcula o `DT-NNN`, escreve o formato e relê o que escreveu — item inválido não fica no disco. Item que muda para `quitado`/`descartado` **arquiva no mesmo commit** — frontmatter ganha o estado final e `encerrado`, e o arquivo move (`git mv`) para `debts/_archive/DEBT_DT-NNN-<topico>_<AAAA>_<MM>_<DD>.md` — muda de lugar, **nunca some** (arquivado não é podado; links não mudam, mesma profundidade). Lições em `debts/LICOES.md`; regras em `debts/README.md`; `DEBT.md` da raiz é o **índice gerado** dos ativos (`debito.py indice`, projeção — ADR-0031; regenere após cadastrar/quitar). IDs `DT-NNN` globais e estáveis, contando as duas pastas. A `fila` grava só os eixos (`P·J·Pr`); o score é derivado na leitura, nunca gravado. Issue/ticket é **projeção** do DT, nunca o substitui; a PR que quita DT com Ticket carrega o vínculo que o `debito.py quitar` imprime (`Closes #N`, ou a chave do Jira), e o job `ci` confere com `debito.py vinculo` — inclusive uma linha `Quita DT-NNN`/`Descarta DT-NNN` por DT arquivado (delta-142). (ADR-0007 · ADR-0020 · ADR-0021 · ADR-0030)
- **Documentação em camadas:** leia o `CLAUDE.md` mais próximo do que você toca; cada subpasta relevante tem o seu. Numa skill, a `SKILL.md` orquestra e o detalhe vive em `references/`.

## Ciclo de features (deltaspec)

- **1 feature = 1 delta spec** em `specs/NNN-nome/` (`spec.md`, `plan.md`, `tasks.md`), conduzida pelo comando `/deltaspec:spec-feature`. Numeração `NNN` **global ao repositório, nunca reinicia** — é ID estável citado em ADRs, commits e TRUTH.md.
- **Estados: proposta → arquivada.** O que há entre os dois (fase, delta mergeada sem archive) é derivado por `check_cycle.py --onde`, nunca declarado. Delta arquivada move para `specs/_archive/` e consolida no **TRUTH** — a fonte da verdade do que vige (deltas antigas são histórico, não verdade), na partição `specs/truth/<dominio>.md` do domínio correspondente. Archive faz parte do "pronto".
- **Mudança pequena não paga pipeline completo:** a spec-feature tem trilha reduzida — perfil `enxuto` (liga/desliga clarify, test-plan e a forma do review) e **`Tipo: bugfix`** (template próprio, pipeline curto: specify → plan curto → implement → review). Regras na tabela "Perfil de execução" e na seção "Delta bugfix" do `cycle.md` da skill.
- **Só o que muda:** a delta declara ADICIONA/MUDA/REMOVE em relação ao TRUTH.md; todo requisito tem cenário DADO/QUANDO/ENTÃO verificável.
- **Planos de implementação: salvar em `specs/NNN-nome/plan.md`** (nunca em `docs/superpowers/plans/` — esta linha é a preferência de local que o writing-plans honra).
- **Este repo é o próprio framework.** Mudança em qualquer skill de `skills/` passa pelo ciclo — inclusive quando a mudança é no que o ciclo diz sobre si mesmo.

## Clean Code

- **Regra fora da orquestração:** as regras canônicas vivem em `references/` (ex.: `skills/projeto-init/references/canonical-rules.md`), consumidas pela `SKILL.md`. A SKILL.md não reimplementa nem duplica o texto da regra — aponta para ele.
- **Não duplicar lógica:** uma função/módulo-fonte por responsabilidade; todos os chamadores passam por ela.
- **Zero valor mágico → constantes nomeadas.** Todo limiar vive como constante nomeada no script (ex.: `TRUTH_LIMITE` em `check_cycle.py`) ou como linha única na regra canônica dona; nada de número solto repetido — inclusive aqui, por isso esta linha não os reproduz.
- **Zero dependência supérflua (YAGNI/DRY):** prefira stdlib e recursos nativos; não adicione framework/lib onde uma função resolve. Os gates usam stdlib (`re`, `pathlib`, `subprocess`, `tomllib`, `sys`) mais **uma única dependência externa admitida: `PyYAML`**, para validar o `doc-profile.yaml` — a renúncia ao parser próprio está na [ADR-0023](docs/adrs/ADR-0023-pyyaml-como-dependencia-admitida.md). Dependência nova exige o mesmo grau de justificativa, nunca um aceno para essa ADR.
- **Funções puras separadas de I/O** (testáveis sem mock).
- **Não refatore conteúdo vendored** (skills de terceiros neste diretório) — elas não são do framework. **Nunca edite output de build** (será sobrescrito).
- **Corrija a causa, não suprima o warning.** Disable de linter é último recurso, sempre com comentário justificando.
- **Nomenclatura:** kebab-case descritivo em arquivos/scripts (com shebang quando executável); snake_case nos módulos Python.

## Testes

- **Co-localização:** a verificação mora junto do código — cada script de gate carrega o próprio `--selftest` com fixtures, em vez de um diretório de testes à parte.
- **TDD** onde a lógica é pura e o contrato é claro (parsers, checks). Recomendado, não obrigatório: dispensa por task exige justificativa registrada no `plan.md`.
- **Comandos do dia a dia:**
  - `python3 skills/spec-feature/scripts/check_cycle.py specs/NNN-nome` (gate da delta em curso)
  - `python3 skills/spec-feature/scripts/check_cycle.py --selftest`
  - A **lista completa** de selftests vive no README (§8, "As checagens automáticas") e é o que o job `ci` executa — não a duplique aqui: a cópia parcial desta seção foi o drift pego pela auditoria 01 (P0-2).
- Ao mudar um template (`references/templates/`), atualize os consumidores **e** as fixtures juntos.
- Onde não há framework de testes, **o CI valida as convenções** (JSON/TOML/YAML, frontmatter das `SKILL.md`, Conventional Commits) e reprova o PR fora do padrão.

## Segurança

- **Secrets nunca versionados:** `.env` no `.gitignore` (+ `chmod 600` local) → em produção viram GitHub Secrets / Key Vault / Doppler.
- **Dados sensíveis/PII fora do git** — nunca relaxe esse `.gitignore`. **Nunca cole dado real** em commit, PR, issue ou ferramenta externa. Sem telemetria/cloud-sync não solicitados.
- **Validação nas duas pontas**; degradação graciosa (o ciclo degrada com aviso quando um plugin falta, nunca quebra).
- **Least privilege / defesa em profundidade:** allowlist de tools MCP só-leitura, `deny` vence, hooks `PreToolUse`/`Stop` para bloquear ações de escrita não previstas. Neste repo a regra está materializada: `.claude/settings.json` registra o hook `guarda-imutaveis.py` (escrita em `_archive/` pede confirmação), e skill com efeito colateral externo tem `disable-model-invocation: true` (delta-061).
- **Identificador de terceiro não entra no que é publicado.** Este repositório é **privado e é a fonte canônica**; o repositório público é **derivado** dele por allowlist ([ADR-0036](docs/adrs/ADR-0036-publicacao-derivada-como-gate-de-confidencialidade.md)). O escopo da regra é o **allowlist de publicação** declarado em `scripts/publica-dist.sh` — `skills/`, `docs/adrs/`, `CHANGELOG.md`, README e manifestos. Ali, nome de organização, de projeto de terceiro, de site interno (Jira/org) ou dado de negócio dele (volume, sistema em uso, prazo, estágio contratual) entram **sob pseudônimo** — `cliente-A`, `caso de referência`, `um repo consumidor` —, e o **fato técnico é o que importa e deve ser preservado** ("validado em produção", "149 issues", "defeito real medido"); o identificador é que sai. Fora do allowlist — `specs/`, `debts/`, `.claude/handoffs/` — o registro segue com **nome real**: ele nunca é publicado, e é o que mantém o registro honesto.
- **O gate roda nas duas pontas, com degradação oposta.** `guarda-confidencialidade.py` lê `.claude/nomes-confidenciais.txt` (**gitignored de propósito**: versionar a lista anularia o propósito dela). Como hook `PreToolUse` é a primeira ponta — `deny` na escrita, e sem o arquivo avisa e libera (degradação graciosa, padrão RNF2). Como `--varre <dir>`, chamado por `publica-dist.sh`, é a segunda — e ali **lista ausente reprova**: publicar é porta de mão única, e sem gate não se atravessa. A defesa principal, porém, é o allowlist, que não depende de a lista estar completa.
- **Supply chain:** GitHub Actions **pinadas por SHA** (+ comentário da versão).
