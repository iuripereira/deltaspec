# ADR-0056: O eixo Spec do review é um agente do plugin, com entradas fechadas e veredito assimétrico

- **Status:** Accepted (2026-11-30, delta-149)
- **Data:** 2026-11-30
- **Supersedes:** [ADR-0013](ADR-0013-selecao-adaptativa-e-bugfix.md) — **apenas na cláusula 1-c, parte do review** ("eixos fundidos num único subagente")
- **Superseded by:** —

## Context

O review em dois eixos (R35, delta-014) despacha o eixo Spec para um revisor geral, `superpowers:requesting-code-review`, com o prompt montado a cada delta. Nada fixa o que ele lê, como classifica nem o que o veredito libera — e o orquestrador costuma mandar junto o plano e a conversa que justificam a implementação, o mesmo material que convenceu quem implementou. Na sabatina de 2026-11-23 o Iuri trouxe um prompt de revisor independente (entradas permitidas e proibidas, cinco critérios, severidades, saída fixa, limites) para ser a base desse eixo.

Três decisões anteriores pesam. A ADR-0014 renunciou à auditoria semântica automatizada no archive: é juízo, não regex, e um gate que é só prompt produz falso negativo confiante. A ADR-0051 renunciou a um agente `testador` e deixou dito que ele "pode nascer depois, carregando a skill". A ADR-0013 (1-c) fundiu os dois eixos num único subagente no perfil enxuto.

## Decision

1. **Agente do plugin.** O eixo Spec é `agents/spec-reviewer.md`, exposto como `deltaspec:spec-reviewer` e descoberto por convenção — o `plugin.json` não declara `agents`, como nos plugins oficiais. `tools: Read, Grep, Glob`; `model: sonnet`.
2. **Entradas fechadas.** O orquestrador entrega no prompt o `spec.md`, o test-plan (ou a dispensa, ou `Tipo: bugfix`), o diff do test-plan desde o veredito do analyze e o diff da branch sem plan, tasks, analyze, memória e handoffs. O agente lê sozinho só o TRUTH.
3. **Test-plan congelado.** CT removido ou enfraquecido depois do analyze é BLOQUEANTE.
4. **Veredito assimétrico.** `REPROVADO` trava a PR enquanto houver BLOQUEANTE aberto, salvo recusa aprovada pelo usuário e registrada no `analyze.md`. `APROVADO` não libera nada: a revisão humana do PR segue obrigatória. É a régua da ADR-0014 aplicada ao agente — falha afirmada com `arquivo:linha` se confere; ausência de falha afirmada por um prompt, não.
5. **Enxuto sem fusão.** No perfil enxuto e no bugfix, o eixo Spec segue no agente e o Qualidade roda inline no orquestrador. Isto substitui a ADR-0013 só na parte do review da cláusula 1-c; clarify sob demanda e test-plan dispensável seguem.

Renúncias:

- **`superpowers:requesting-code-review` como motor do eixo Spec** — revisor geral com prompt montado a cada delta é o problema que esta ADR resolve.
- **Hook em `gh pr create` que barre PR com REPROVADO** — exigiria persistir o veredito num formato lido por script, com selftest e CI, para travar o que a fase review já trava, e a recusa legítima de BLOQUEANTE passaria a pedir bypass. Fica a disciplina do ciclo, como na ADR-0051.
- **Bash no agente** — ele montaria as próprias entradas e escaparia das proibições; `git diff` e `graphify` são do orquestrador.
- **`model: inherit`** — o eixo Spec rodaria no modelo da sessão; `sonnet` fixa custo e comportamento do revisor, qualquer que seja o modelo de quem implementou.

## Consequences

- Fica mais fácil: o eixo Spec tem contrato fixo de entrada, critério, severidade e formato, e o relatório entra no `analyze.md` sem reformatação.
- Fica mais difícil: o agente só existe no plugin instalado. Até o release com ele e o `/plugin update`, toda delta usa o fallback inline; a própria delta-149 se revisa com o corpo do agente como prompt de subagente genérico.
- Proibição de leitura é instrução, não permissão: `Read` não restringe caminho. A defesa é o material não estar no prompt.
- O `claude plugin validate` (2.1.288) reprova YAML quebrado no frontmatter do agente e avisa description ausente, mas não confere `tools`, `model` nem `name` (medido em 2026-11-30); esses três ficam com o test-plan da delta-149 e um débito.
- R14, a skill `spec-review` e o DT-113 não mudam: o `spec-reviewer` julga a entrega, não a spec.
