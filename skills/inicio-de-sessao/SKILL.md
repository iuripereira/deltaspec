---
name: inicio-de-sessao
description: >-
  Use when the user opens the day or resumes work on a configured project and asks what to do next,
  where they stopped, or what the current state is. Triggers include "/deltaspec:inicio-de-sessao",
  "bom dia", "o que eu faço hoje", "onde eu parei", "estado do projeto", "início de sessão",
  "abrir a sessão". Not for conceptual questions about git or for auditing a single repository.
argument-hint: "<projeto> [foco]"
---

# inicio-de-sessao

## Visão geral

O painel vem só do script: o estado de cada delta é derivado do git a cada execução, e a fila declara intenção e dependência, nunca status. Sua parte é repassar o que o script imprimiu, processar as anotações da nota e nomear um passo.

## Passos (nesta ordem, sem pular)

1. **Descubra o projeto.** O primeiro argumento é o nome da config (`~/.claude/sessoes/<projeto>.toml`). Veio só "bom dia", sem projeto? Pergunte qual: o script lista os configurados e recusa adivinhar pela pasta corrente; você também.
2. Rode `python3 ${CLAUDE_PLUGIN_ROOT}/skills/inicio-de-sessao/scripts/sessao.py <projeto> [foco] --gravar`. Foco: texto livre; omitido, herda; `sem` limpa.
3. **Saída diferente de 0: repasse a saída do script como veio e pare.** Se ela começar com `# … ainda não tem fila`, ela já é a semeadura: peça o `depende_de` de cada item. Nenhum outro caso tem estado para você montar.
4. **Processe as anotações da nota** — [references/anotacoes.md](references/anotacoes.md). É o único passo que grava fora do script.
5. Componha a resposta com a receita abaixo.
6. Pare. Sem o "pode ir" você não roda mais nada; o comando do Próximo passo é texto, e só de `git`/`gh`.

Regras de estado, ondas, caminho crítico, conflito, sinais, foco e bancada: `scripts/fila.py`. Não as reescreva aqui.

## A resposta (o que ela É, nesta ordem)

**Sessão DD/MM — <título do projeto>**

⚠️ **Divergências** — só se o script listou; copie as linhas dele. `delta ativa fora da fila` ou vira PR nesta sessão, ou a resposta diz que ficou de fora e por quê.

*Desde <data da última sessão>:* 3 linhas, condensando o log do script.

**Estado agora** — a tabela do script e as linhas que a seguem (caminho crítico, rebase), sem editar. "Rebase no início do dia" é recomendação: repasse, nunca execute.

**Bancada** — o bloco `## Bancada` do script, sem editar. SUJA no topo vira frase sua: trabalho não commitado se perde primeiro.

**Grafo** — o bloco `mermaid` do script.

**Nota** — o caminho do `> nota:` e a linha de motivo, se veio.

**Sua nota, processada** — só se houve anotação nova: as linhas que você acrescentou ao rastro.

**Próximo passo (1 só):** o item 1 da seção "Próximo": o que é, por que é esse (estado, trava e foco, quando o foco o escolheu), o comando para começar, e `~N min` para a próxima tarefa que o script imprimiu. O script imprime a tarefa; os minutos são estimativa sua, sempre.

**Na fila depois dele:** os itens 2 e 3, uma linha cada.

## Regras

- Nunca edite a fila sozinho; item novo sai de `sessao.py <projeto> --semear --so-novos` e entra por PR no repositório dono.
- Tudo `MERGED` → "fila vazia, precisa de spec nova". Pare.
- Nomes reais de repositório ficam na config, fora do plugin; nunca nos arquivos desta skill.
- Antes de qualquer comando além do passo 2 e do `debito.py novo` do passo 4, ou se a resposta tiver mais de um passo, leia [references/sinais-de-alerta.md](references/sinais-de-alerta.md).
