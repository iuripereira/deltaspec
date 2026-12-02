# As anotações da nota

A nota tem duas seções que o script não escreve: `## Minhas anotações`, do usuário, e `## Sua nota, processada`, o rastro que você deixa. As duas voltam intactas a cada regravação — por isso nada se perde, e por isso a mesma anotação chega de novo em toda execução do dia.

1. Leia a nota do caminho do `> nota:`. Sem essa linha o script não gravou: pule este passo e diga por quê na resposta.
2. Cada item de lista ou parágrafo de `## Minhas anotações` é uma anotação. **Já citada no rastro = já processada** — pule. Sem essa conferência, a segunda execução do dia transforma o mesmo item em dois débitos.
3. Grave cada anotação nova no destino da classe dela:

| A anotação é | Destino | Linha no rastro |
|---|---|---|
| débito ou pendência de um repositório da config | `python3 ${CLAUDE_PLUGIN_ROOT}/skills/handoff/scripts/debito.py novo <raiz do repositório>` | `- "<trecho>" → DT-NNN (<sigla>)` |
| pendência sem repositório da config | a rota **local** da skill `eu-tenho-tdah` ([destinos-fora-de-repo.md](../../eu-tenho-tdah/references/destinos-fora-de-repo.md)) | `- "<trecho>" → <o que a rota gravou>` |
| contexto — decisão, fato do dia, lembrete já resolvido | nenhum: ela fica na nota, verbatim | `- "<trecho>" → contexto` |
| não sabe classificar | a rota **local**, como pendência — anotação nunca fica sem destino | `- "<trecho>" → <o que a rota gravou> (sem classe)` |

4. Acrescente as linhas ao fim de `## Sua nota, processada`. Nada acima desse heading é seu, e linha antiga do rastro não se reescreve.

`<trecho>` é o começo da anotação, o bastante para achá-la. A raiz do repositório é `workspace`/`[repos].<SIGLA>` da config que o script acabou de ler (`~/.claude/sessoes/<projeto>.toml`, ou `$CLAUDE_CONFIG_DIR/sessoes/` quando a variável existe); os campos do débito saem de `debito.py novo --help`, e a gramática deles é a do `debts/README.md` do repositório de destino — nada disso pede busca no plugin nem na casa do usuário. O `debito.py novo` escreve e não commita: o item aparece na **Bancada** como SUJA até entrar na próxima PR daquele repositório — visível, nunca perdido.
