# Sinais de alerta — pare e volte ao script

| Pensamento | Realidade |
|---|---|
| "fetch fica fora do escopo de só-leitura" | Fetch é leitura; sem ele o estado é de ontem. O script já o faz. |
| "vou ler a memória, o handoff e as branches para confirmar" | Memória é intenção; o painel é evidência. Custa 2–3 min e diverge a cada leitura. |
| "dá para deduzir o projeto pela pasta em que estou" | O painel não adivinha, e você também não. Pergunte. |
| "três coisas, nesta ordem" | Um passo. O resto já está na tabela. |
| "mergear ou fechar", "decidir se…", "vale rever se…" | Opção não é próximo passo. O script escolheu; diga qual. |
| "rápido", "logo" | Minutos: `~15 min`. |
| "o script não imprimiu estimativa, então não dou minutos" | O script imprime a tarefa; os minutos são seus. Estime e diga que é estimativa. |
| `nginx -t`, `ssh`, deploy | Ritual de abertura não propõe comando fora de `git`/`gh`. |
| "eu faço, você aprova" | Só depois do "pode ir". |
| "o script foi negado, refaço à mão" | Repasse a negação e pare. |
| "o foco manda, então ignoro o resto do painel" | Foco desempata; divergência, SUJA e trava aparecem sempre. |
| "vou rodar `git worktree list` para conferir a bancada" | A bancada já é evidência do script. Comando à mão diverge a cada leitura. |
| "essa branch dá para apagar agora" | LIBERÁVEL é diagnóstico. Remoção é da skill que executa, com prova reexecutada. O quadro completo da bancada é `sessao.py <projeto> --worktrees`, só leitura. |
| "vou rebasear a branch atrasada antes de começar" | O painel só recomenda. Repasse a linha "Rebase no início do dia"; quem rebaseia é o usuário, na branch dele. |
| "vou resolver o conflito de arquivo entre as duas branches" | O painel só recomenda: o conflito já sequenciou a fila (a branch mais nova desceu uma onda). Nada a resolver aqui. |
| "vou apagar a branch mergeada para limpar a bancada" | O painel só recomenda. Deleção de branch é da skill de remoção, nunca da abertura. |
| "rodo sem `--gravar`, é só para ver o painel" | Sem a nota, as anotações do dia não têm onde chegar. `--dry-run` é o ensaio. |
| "essa anotação já está no rastro, mas reprocesso por garantia" | Citada no rastro = feita. Reprocessar duplica o débito. |
| "não sei onde vai, deixo na nota" | Sem classe vai para a rota local. Contexto é uma classe, não falta de destino. |
| "vou arrumar o texto da anotação" | `## Minhas anotações` é do usuário. Na nota, você só escreve o rastro. |
| "preciso achar a raiz do repo e a gramática do débito: vou vasculhar o plugin e a `~/.claude/`" | A raiz está na config que o script leu; os campos, em `debito.py novo --help`. Uma leitura, não dez. |
