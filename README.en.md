<!-- Espelho sancionado do README.md (DT-015): tradução integral — mudou lá, sincronize aqui no mesmo change. -->
# deltaspec

**Spec-Driven Development via delta specs**, for [Claude Code](https://claude.com/claude-code).

**[Leia em português](README.md)** · Project language is PT-BR — this English README and the summary in [CONTRIBUTING.md](CONTRIBUTING.md) are the sanctioned exceptions.

Instead of maintaining a giant requirements document that ages badly, each feature writes **only what changes**. A single file — `specs/TRUTH.md` — holds what is true today.

> **It's git, applied to requirements.** Each feature is a spec *commit* (ADICIONA / MUDA / REMOVE — adds / changes / removes). `TRUTH.md` is the *working tree*: the current state, with every commit already applied. Old specs go to `specs/_archive/` — they are history, not truth.

[Current version: tags](https://github.com/iuripereira/deltaspec/tags) · 25 skills · MIT License

---

## Table of contents

1. [The problem](#1-the-problem)
2. [Installation](#2-installation)
3. [Start a project](#3-start-a-project)
4. [The lifecycle of a feature](#4-the-lifecycle-of-a-feature)
5. [Day to day](#5-day-to-day)
6. [The debt register](#6-the-debt-register)
7. [The skills](#7-the-skills)
8. [The automated checks](#8-the-automated-checks)
9. [Where everything lives](#9-where-everything-lives)

---

## 1. The problem

You write a 40-page PRD, ship 3 features — and the PRD is already lying. Nobody rewrites the whole document on every change, so it becomes fiction.

deltaspec's way out: **the big document is never written by hand.** It is assembled from the deltas.

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart LR
    d1("delta-001<br>ADDS R1, R2") --> T
    d2("delta-002<br>CHANGES R2<br>ADDS R3") --> T
    d3("delta-003<br>REMOVES R1") --> T
    T("specs/TRUTH.md<br><b>what is true today</b>")
    T --> arq("specs/_archive/<br>delta history")

    classDef delta fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef verdade fill:#f9c3d4,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef hist fill:#f4eccd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class d1,d2,d3 delta
    class T verdade
    class arq hist
```

What this gives you:

| You get | How |
|---|---|
| A spec that doesn't lie | `TRUTH.md` only changes at archive time, and only with what the delta declared |
| Cheap context for the AI | The AI reads only the relevant TRUTH partition — short by rule (`RNF1`) — instead of a whole PRD |
| Traceability | Every requirement has a fixed ID (`R7`, `RNF2`) and shows which delta it came from: `R7 (delta-006)` |
| Requirements can't vanish by accident | A script compares `TRUTH.md` before and after: if something disappeared without a declared `REMOVE`, the PR is blocked |

---

## 2. Installation

### 2.1 The plugin — 2 commands inside Claude Code

```
/plugin marketplace add iuripereira/deltaspec
/plugin install deltaspec@deltaspec
```

Done: the 25 skills show up under the `deltaspec:` prefix. To update later, `/plugin update deltaspec@deltaspec` — without the marketplace's `@deltaspec`, the plugin is not found.

### 2.2 The engines — clone + 1 command

deltaspec **coordinates**; third-party plugins **do** the heavy lifting of each phase. Clone the repository and run the installer — so you can read the script before executing it:

```bash
git clone https://github.com/iuripereira/deltaspec
bash deltaspec/scripts/instala-motores.sh
```

### 2.3 The gates — 1 dependency

```bash
pip install pyyaml
```

The framework's single external dependency, used to validate `doc-profile.yaml` ([ADR-0023](docs/adrs/ADR-0023-pyyaml-como-dependencia-admitida.md)). Without it the gates stop with a message asking for this command; everything else is the Python 3.11+ standard library.

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart LR
    c("deltaspec<br><b>coordinates</b><br>cycle · contracts · checks")
    sp("superpowers<br>plan · implement")
    po("ponytail<br>keeps code lean")
    mp("mattpocock-skills<br>interviews the spec")
    mx("max<br>writes the discovery PRD")
    dd("diagram-design<br>polish<br><i>optional</i>")
    gf("graphify<br><i>optional</i>")
    fb("plugin missing?<br>the phase runs in simple mode<br>+ a degradation warning")

    c --> sp
    c --> po
    c --> mp
    c --> mx
    c --> dd
    c --> gf
    sp -.-> fb
    fb -.-> c

    classDef core fill:#f9c3d4,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef motor fill:#cfeadd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef aviso fill:#f4eccd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class c core
    class sp,po,mp,mx,dd,gf motor
    class fb aviso
```

Each one covers a front: [`superpowers`](https://github.com/anthropics/claude-plugins) runs plan and implement; the Spec axis of review belongs to an agent shipped with deltaspec itself, `spec-reviewer`; `ponytail` holds back over-engineering; `mattpocock-skills` interviews the spec (`grilling`) and models the domain (`domain-modeling`); `max` writes the discovery PRD (`write-prd`); [`diagram-design`](https://github.com/cathrynlavery/diagram-design) is **optional** and only kicks in when a project declares it — polish for client/management docs comes from a native engine, with no third-party plugin on the default path ([ADR-0029](docs/adrs/ADR-0029-apresentacao-como-modo-e-html-autocontido-canonico.md)); `graphify`, also optional, provides a code graph as a citable source (`file:line`).

> **Golden rule:** a missing plugin **never breaks the cycle**. The phase falls back to the simple path described in [`adapters.md`](skills/spec-feature/references/adapters.md) and you get a warning telling you which phase lost power.

### 2.4 Mermaid — the only required CLI

```bash
npm install -g @mermaid-js/mermaid-cli
```

Other renderers (DBML, PlantUML, D2, Structurizr) and the PDF/DOCX exporter only come in if the project's `doc-profile.yaml` asks for them — the [`doc-entregavel`](skills/doc-entregavel/SKILL.md) skill lists the commands at the right time.

---

## 3. Start a project

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart LR
    a("1<br>projeto-init") --> b("2<br>gh repo create<br>+ projeto-infra")
    b --> c("3<br>spec-feature<br><b>delta-001</b>")
    c --> d("4<br>spec-feature<br>on every increment")
    d --> d

    classDef passo fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef primeira fill:#cfeadd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class a,b,d passo
    class c primeira
```

**1. Prepare the folder.**

```
/deltaspec:projeto-init
```

It figures out the project type, writes the `CLAUDE.md` from the canonical rules, creates the base files and checks that the engines are installed. **It never overwrites anything:** if a `CLAUDE.md` already exists, you get a `CLAUDE.generated.md` next to it, with the diff, and you decide what to merge.

**2. Protect the repository** (after creating the remote on GitHub):

```
/deltaspec:projeto-infra
```

Branch protection, CI, Conventional Commits check, assisted review. Running it again breaks nothing — the second run just reports what was already there.

Releasing is two skills, nothing by hand: `/deltaspec:criar-release X.Y.Z` validates the version against the latest tag, cuts the release branch, releases the `CHANGELOG.md` and opens the PR to `main`; `/deltaspec:release` merges on green checks, creates tag and Release in one call on the merge commit and dispatches the deploy from the tag, when the project declares one. Where a `develop` exists, it syncs `main → develop` through a `sync/X.Y.Z` PR whose CHANGELOG is checked as a set of bullets — none lost, none unreleased pushed under the version — and confirms that `main` is an ancestor of `develop`; on the framework itself, it also publishes the public derivative. Stopped halfway? Run it again: it checks what is already done and resumes from the first missing step. The version is the only human decision.

Also enable the pre-commit gate, once per clone:

```bash
git config core.hooksPath .githooks
```

**3. Write the first feature.**

```
/deltaspec:spec-feature
```

**delta-001 is always the walking skeleton**: the smallest slice that works end to end. Never "the whole system" — the big vision becomes the "Não implementado" (not implemented) section of `TRUTH.md`.

**4. Repeat on every increment.** `TRUTH.md` grows on its own, one archive at a time.

> **Existing project?** Nothing is overwritten or migrated without you asking. Missing files are created, `.gitignore` only receives new lines, `TRUTH.md` is born empty and grows with the **new** deltas, and numbering continues from the highest number already used.

---

## 4. The lifecycle of a feature

One feature = one `specs/NNN-nome/` folder with `spec.md`, `plan.md` and `tasks.md`. It declares two states in the `spec.md` header:

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
stateDiagram-v2
    direction LR
    [*] --> proposta : specify
    proposta --> arquivada : archive
    arquivada --> [*]

    classDef prop fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef arq fill:#cfeadd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class proposta prop
    class arquivada arq
```

- **proposta** (proposed) — from specify to archive: spec, plan, code and review all happen here.
- **arquivada** (archived) — the folder moves to `specs/_archive/NNN-nome/` **and** `TRUTH.md` is updated.

In between, the phase isn't declared: `check_cycle.py --onde` derives from the artifacts and git which phase the delta is in, whether it already reached the integration branch, and what the next step is. A merged delta still outside `_archive/` is flagged by the gate.

> **Archiving is part of "done".** A feature without its archive is an unfinished feature. The version tag is cut on the merge that closes the delta.

The `NNN` number **never resets**: it is cited in ADRs, commits and in `TRUTH.md` itself.

### The phases

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart TD
    desc("descoberta<br><i>optional, before everything</i>") -.-> spec
    spec("specify<br>opens the delta") --> cla("clarify<br>the interview that pokes holes")
    cla --> plan("plan<br>how to build")
    plan --> tk("tasks<br>order and parallelism")
    tk --> tp("test-plan<br>one case per requirement")
    tp --> an{"analyze"}
    an -->|blocked| spec
    an -->|cleared| imp("implement<br>TDD + ponytail")
    imp --> rev("review<br>spec × quality")
    rev --> arc("archive<br>updates TRUTH.md")
    arc --> pr("PR + tag")

    classDef inicio fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef fase fill:#ffffff,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef porta fill:#f0b040,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef fim fill:#cfeadd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class desc,spec inicio
    class cla,plan,tk,tp,imp,rev fase
    class an porta
    class arc,pr fim
```

| Phase | The question it answers | What comes out |
|---|---|---|
| **descoberta** (discovery) | "What exists today, really?" | dossier of the current process, with a confidence level on every claim |
| **specify** | "What changes in what is already true?" | `spec.md` with ADICIONA/MUDA/REMOVE blocks |
| **clarify** | "Where is this spec fragile?" | spec revised after the interview |
| **plan** | "How do we build it?" | `plan.md` |
| **tasks** | "In what order? What can run in parallel?" | `tasks.md` with `(dep: T1, T2)` dependencies — and, when `doc-profile.yaml` enables `motores.jira`, the `tickets.md` projected to Jira (epic + tickets + blocking links) |
| **test-plan** | "How do I prove each requirement works?" | `test-plan.md` with `cobre: Rn` (covers) |
| **analyze** | "Do the documents agree with each other?" | `analyze.md` with a LIBERADO (cleared) or BLOQUEADO (blocked) verdict |
| **implement** | — | code + tests |
| **review** | "Does the code do what the spec promised? Any fat left?" | findings from both axes |
| **archive** | "What becomes true?" | updated `TRUTH.md` + delta moved |

### Not every feature needs the full cycle

At specify time the AI **suggests** a profile, with a one-line justification. It **only takes effect if you approve it**, and the approval is recorded in the spec header.

| Stage | `completo` (full) | `enxuto` (lean) |
|---|---|---|
| clarify | always | only if ambiguity shows up |
| test-plan | required | waivable, with a written reason |
| review | two axes in parallel | Spec axis in the agent, Quality axis inline |
| plan · tasks · analyze · archive | in full | in full |

Bug fixes have their own path (`Tipo: bugfix`): a template with symptom, reproduction, root cause and regression test, and a short pipeline — specify → plan → implement → review. If the bug doesn't change a requirement, it archives **without** touching `TRUTH.md`.

---

## 5. Day to day

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart LR
    s1("open:<br>read HANDOFF.md") --> s2("spec-feature<br>opens or resumes the delta")
    s2 --> s3{"risky<br>delta?"}
    s3 -->|yes| s4("spec-review")
    s3 -->|no| s5
    s4 --> s5("implement → review<br>→ archive → PR")
    s5 --> s6("close:<br>handoff")

    classDef borda fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef meio fill:#ffffff,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef porta fill:#f0b040,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class s1,s6 borda
    class s2,s4,s5 meio
    class s3 porta
```

Two hygiene rules hold up the rest:

- **1 session = 1 branch = 1 scope.** Work from another topic showed up? It becomes another branch — or a `DT-NNN` file in `debts/ativos/`.
- **Write facts to `.claude/memory/` throughout the session; at the end, `/deltaspec:handoff` routes debts, updates each front's `agora-*` fact and regenerates the projections (`memoria.py indice .`).**

---

## 6. The debt register

What you notice in the middle of a task must not depend on your memory. **Every tangent becomes a file with a stable ID** — and the order to attack them comes from the axes you assigned, not from the opinion of whoever is tired at the end of the day.

```mermaid
%%{init: {'theme':'base','themeVariables':{'lineColor':'#5b6472','primaryTextColor':'#1f2937','primaryBorderColor':'#2b2b2b','edgeLabelBackground':'#ffffff'}}}%%
flowchart LR
    t("tangent<br>mid-task") --> r{"register<br>reachable?"}
    r -->|yes| a("debts/ativos/<br><b>DT-NNN</b>")
    r -->|no| l("capture register<br>route from your CLAUDE.md")
    l -.->|became repo work| a
    a --> f("queue<br>order derived at read time")
    f --> q("debts/_archive/<br>changes state, never vanishes")

    classDef entrada fill:#cfe9f3,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef porta fill:#f0b040,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef reg fill:#f9c3d4,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    classDef fim fill:#cfeadd,stroke:#2b2b2b,stroke-width:1.5px,color:#1f2937
    class t,l entrada
    class r porta
    class a,f reg
    class q fim
```

| Nature | What it is |
| --- | --- |
| `débito` | a technical problem to fix when its trigger fires |
| `pendência` | work or a decision left over from an archived delta |
| `guarda` | a warning **not** to "fix" immutable history — protection, not work |

Every active item is a `debts/ativos/DEBT_DT-NNN-<topic>.md` file with frontmatter (`id`, `natureza`, `estado`, `fila`, `descricao`) and, in the body, the **Local** and the **Gatilho** for re-evaluation. The item is never hand-written: `debito.py novo` computes the `DT-NNN` and refuses an incomplete registration. The three axes of `fila` — how much it costs to pay, the friction already observed, and the chance of recurring — order the list by a score computed at read time; the root `DEBT.md` is a regenerable projection, never the source. A resolved item **changes state and folder**: it moves to `debts/_archive/`, leaving the queue without leaving the repository. The full rules live in `debts/README.md`.

```bash
# registers an already-validated item — computes the DT-NNN, refuses a missing field
python3 skills/handoff/scripts/debito.py novo . --natureza débito \
  --descricao "observable symptom" --fila P3·J3·Pr9 \
  --local "[artifact](path/from/root.py)" --gatilho "when to re-evaluate"

# what to do first — ordered queue, warning about forgotten items
python3 skills/handoff/scripts/debito.py fila .

# regenerates the urgency index in DEBT.md (a projection, ADR-0031)
python3 skills/handoff/scripts/debito.py indice .
```

The **lesson** is the third resident of `debts/`: a post-mortem with no pending action, a `debts/licoes/LICAO_L-NNN-<topic>.md` file with the rule that sticks as the title, what happened, the cause (a gap in the system or the process, never "human error"), the outcome, and the prevention — each item pointing to the check, the `DT-NNN`, or the discipline that keeps it from recurring. It is born via `licao.py nova`, never by hand; `debts/LICOES.md` is the generated index, and CI fails on a divergent index ([ADR-0042](docs/adrs/ADR-0042-licoes-em-arquivo-por-item.md)).

```bash
# registers an already-validated lesson — computes the L-NNN, refuses a missing field
python3 skills/handoff/scripts/licao.py nova . \
  --descricao "the rule that sticks" --familia kebab-name --deteccao gate --prevencao disciplina \
  --origem "delta-NNN · PR #N" --corpo-arquivo body.md

# regenerates debts/LICOES.md from debts/licoes/ (a projection, ADR-0042)
python3 skills/handoff/scripts/licao.py indice .
```

**Outside a project with a reachable register, nothing is lost.** The [`eu-tenho-tdah`](skills/eu-tenho-tdah/SKILL.md) skill registers the pending item as a `DT-NNN` in the `debts/` of the **repository of the artifact** it cites — or, with no register there, in a **capture register** — a repository with `debts/`, whose **route** you declare in your own `CLAUDE.md`; the framework names routes, never machine paths — with a queue and aging like any other item, closes with a commit and no push when the destination is versioned, and migrates the item to the owning repo's `debts/` as soon as it becomes real work. A repository that wants its own register declares `deltaspec.registro: proprio` in `doc-profile.yaml`, and `debito.py novo` creates it on the first entry. It is the counterpart of [`handoff`](skills/handoff/SKILL.md), which does the same routing at the end of a session.

> **A ticket is a projection, never the source** ([ADR-0021](docs/adrs/ADR-0021-projecao-de-tickets.md)). The item lives in the repository; Jira or GitHub Issues gets a derived copy, and `debito.py diff` flags it when the two drift apart.

---

## 7. The skills

Twenty-four cycle commands, in the order you meet them. Click a name to read the skill's details.

| Skill | What it's for | When to use it |
|---|---|---|
| [`projeto-init`](skills/projeto-init/SKILL.md) | Turns any folder into a project that follows the conventions: `CLAUDE.md`, base files, `specs/` | Once per repository |
| [`projeto-infra`](skills/projeto-infra/SKILL.md) | Protects `main` and gets PRs to green checks | After creating the repo on GitHub. Needs authenticated `gh` |
| [`descoberta`](skills/descoberta/SKILL.md) | Turns raw material (meetings, spreadsheets, a process in someone's head) into a dossier where every claim states its source and confidence level, and keeps the stakeholder question registry (one `QT-NNN` file per question, index generated by `questao.py`) | No validated PRD, or raw material to digest |
| [`rodada-insumos`](skills/rodada-insumos/SKILL.md) | Reconciles a new client input into the living records: mining, decision gate with the user, PRD-proposal bump with a frozen deliverable, open PR | A new meeting/message/spreadsheet/answer arrived in a project that already has a PRD-proposal |
| [`spec-feature`](skills/spec-feature/SKILL.md) | Drives an increment from specify to PR, skipping nothing. The command you use the most | On every feature |
| [`spec-review`](skills/spec-review/SKILL.md) | Tries to poke holes in the spec **before** it becomes code: fragile assumptions, unhandled errors, external contracts | Optional; recommended when the spec touches security, persistent data or a new dependency |
| [`guarding-doc-integrity`](skills/guarding-doc-integrity/SKILL.md) | Keeps a value repeated across 5 files from drifting apart: one topic has one owner file, the rest link to it | A value changed in a repository with canonical documents |
| [`handoff`](skills/handoff/SKILL.md) | Closes the session into the right files: each front's `agora-*` fact in `.claude/memory/` and the regenerated `MEMORY.md`/`HANDOFF.md` projections (repo without memory: one handoff per session in `.claude/handoffs/` and the hand-kept index), the `debts/` registry and the state of the current delta | At the end of the day — or before clearing the context |
| [`ticket-to-jira`](skills/ticket-to-jira/SKILL.md) | **Obsolete** — the contract is in [`handoff/references/projecao-jira.md`](skills/handoff/references/projecao-jira.md). Repo → Jira projection contract: markdown never lands raw (always ADF via `md_para_adf.py`), per-type description templates, one-way sync and idempotency | Don't use — see `handoff` (`projecao-jira.md`) |
| [`doc-entregavel`](skills/doc-entregavel/SKILL.md) | Freezes a signable PDF/DOCX for the client, with a signature cover page and rendered diagrams | Projects with `publico.cliente: true` |
| [`gerar-diagrama`](skills/gerar-diagrama/SKILL.md) | Turns a natural-language description into the diagram source: it classifies the category and derives the tool from the normative table, instead of letting you pick | You need a diagram and do not want the wrong tool |
| [`modelo-dados`](skills/modelo-dados/SKILL.md) | Keeps the data model in three layers with a single owner each: a conceptual `data-model.md` whose ERD is **derived** from the `.dbml`, plus a gate that flags orphan entities and hand-edited diagrams | Project with `modelo-dados` mandatory in `doc-profile.yaml` |
| [`status-pmo`](skills/status-pmo/SKILL.md) | Builds the PMO status site (dashboard with %/phase/traffic light, gantt with milestones, per-project one-page) the same way every time | Portfolio/project reporting status to management |
| [`audit-workspace`](skills/audit-workspace/SKILL.md) | Audits consistency across repos in a multi-repo workspace: links crossing a repo boundary, hardcoded absolute paths, a documented gate with no CI calling it | Workspace went through a rename/split/merge |
| [`git-guard`](skills/git-guard/SKILL.md) | Measures the gap between the git conventions you wrote down and the ones actually enforced: versioned secrets, a pre-commit gate that is configured but inert, no agent-layer guard, oversized commits | Auditing git hygiene for one repo or a whole workspace |
| [`project-review-dotclaude`](skills/project-review-dotclaude/SKILL.md) | **Obsolete** — use [`audit-workspace`](skills/audit-workspace/SKILL.md) (`.claude/` mode). Measures whether `.claude/` holds only what Claude Code reads, plus `handoffs/`: parked plans and prompts, a legacy `commands/` folder, runtime leftovers with no rule in the versioned `.gitignore`, a hook cited but not committed, a canonical document in the wrong place | Don't use — see `audit-workspace` |
| [`pedido-insumos`](skills/pedido-insumos/SKILL.md) | Generates one chase-up e-mail per owner from the project's living record of pending inputs, instead of rebuilding the list every round | Client inputs are late and the chase-up must be per person |
| [`replan-doc`](skills/replan-doc/SKILL.md) | Re-plans a plan already in execution against what the repo learned after it: collection driven by a target map, sourced facts, a new dated plan with checkable tasks — the previous one stays intact | The plan went stale: a dossier, an answer, grilling output, a handoff or a debt arrived after it |
| [`busca-falhas`](skills/busca-falhas/SKILL.md) | Writes tests after implement to find faults, driven by the coverage map, and lets the requirement decide what may change when a test goes red: the code, or the test citing its Rn — never the expected value just to pass | After the implement of a full-profile delta; red CI under pressure to "make it green"; coverage gate |
| [`lote-debitos`](skills/lote-debitos/SKILL.md) | Fixes several small, independent `DT-NNN` items in one pass: one subagent and one worktree per debt, each repo's own local gate per item, and a mandatory stop before any push or PR | The queue piled up small items and closing one at a time does not scale |
| [`inicio-de-sessao`](skills/inicio-de-sessao/SKILL.md) | Opens the day with every delta's state derived from git — never from a status field —, the bench of worktrees and branches holding unsaved or stalled work, and ONE next step | Resuming a configured project and needing to know where it stopped |
| [`criar-release`](skills/criar-release/SKILL.md) | Cuts the release with no hand-written recipe: validates the requested version against the last tag and the commits (`versao_corte.py` — only the immediate successor passes), cuts `release/X.Y.Z` from `develop` (or from `main`, without `develop`), releases the `[Não lançado]` section with `--liberar`, opens the PR and waits for the checks. Hotfix in two phases: `--hotfix` creates `hotfix/X.Y.Z` from `main` and stops; the second call, with the fix, cuts it. In a plugin repository, the preflight lists dormant skills and skills whose frontmatter changed in the PR, without blocking. | When `[Não lançado]` has something to ship and you decided the version |
| [`release`](skills/release/SKILL.md) | Publishes the cut version: merge of the release/hotfix PR (merge commit with `develop`, squash without), tag + Release from the CHANGELOG section, deploy by tag, `main→develop` sync through `sync/X.Y.Z` checked as a set of bullets and `main ⊆ develop` verified by `merge-base --is-ancestor`. Resumable: running it again continues from the first missing step | When the `release/*` or `hotfix/*` PR is green — or to resume a publication that stopped halfway |
| [`memoria`](skills/memoria/SKILL.md) | Keeps one fact per file in `.claude/memory/`; wired by the plugin's `hooks/hooks.json` in every repo that has that folder, injects the index at session start (`SessionStart` hook), asks for the front's fact before the session stops (`Stop` hook, once per session) and generates `MEMORY.md` and `HANDOFF.md` as projections; user preferences wait for approval in `inbox/` (`memoria.py aprovar`), and the `memoria.py check` gate runs in CI; `semear.py` migrates a hand-written `HANDOFF.md` | During the session, whenever a fact appears that is not an ADR, debt, lesson or requirement |

The twenty-fifth is not a command: [`eu-tenho-tdah`](skills/eu-tenho-tdah/SKILL.md) is always on and delivers two axes — it shapes the answer (action before context, ranked lists, a concrete next step) and gives every tangent a destination: a pending item becomes a record in the system from [section 6](#6-the-debt-register), never an invitation at the end of the answer.

**spec-review or analyze?** analyze checks whether the documents **agree with each other** (mechanical). spec-review debates the **merit** of the spec.

---

## 8. The automated checks

The idea: **integrity can't depend on whoever is tired.** A human forgets, an optimistic AI does too. The script doesn't.

Everything runs **on your machine** — at the analyze phase, at archive time and on pre-commit ([ADR-0001](docs/adrs/ADR-0001-gates-rodam-local.md)). A single external dependency: `pip install pyyaml`, to validate `doc-profile.yaml` ([ADR-0023](docs/adrs/ADR-0023-pyyaml-como-dependencia-admitida.md)); everything else is the Python 3.11+ standard library.

```bash
# the delta's cycle: acceptance, coverage, state, lossless archiving,
# TRUTH size, task dependencies (all C checks of the script)
python3 skills/spec-feature/scripts/check_cycle.py specs/NNN-nome

# mirrored values across documents and relative links
# (no deps.toml at the root — the derived repo's case — swap "." for "--links-only .")
python3 skills/guarding-doc-integrity/scripts/validate_integrity.py .

# CHANGELOG entry shape: category, length, PR reference, ordering, footer
python3 skills/spec-feature/scripts/check_changelog.py CHANGELOG.md

# a PR that settles a DT with a Ticket carries the link (Closes #N or the Jira key);
# the ci job runs the same command with the PR text (--pr-arquivo)
python3 skills/handoff/scripts/debito.py vinculo . --base origin/main --head HEAD
```

A HIGH or CRITICAL finding fails the command — and implement doesn't start. The most important check is **lossless archiving**: a requirement that vanished from `TRUTH.md` without a declared `REMOVE` is CRITICAL.

`check_cycle.py` **tells you it is partial**: it names the checks it ran and reminds you that "scope creep" and "canonical rule violated" remain human judgment. Automating those would produce a confident false "all clear" — the full list is in the [skill](skills/spec-feature/SKILL.md).

Every script carries its own test:

```bash
python3 skills/spec-feature/scripts/check_cycle.py --selftest
python3 skills/spec-feature/scripts/check_changelog.py --selftest
python3 skills/spec-feature/scripts/montar_changelog.py --selftest
python3 skills/guarding-doc-integrity/scripts/validate_integrity.py --selftest
python3 skills/guarding-doc-integrity/scripts/ancora.py --selftest
python3 skills/spec-feature/scripts/itens.py --selftest
python3 skills/spec-feature/scripts/tickets.py --selftest
python3 skills/handoff/scripts/debito.py --selftest
python3 skills/handoff/scripts/guarda-debito.py --selftest
python3 skills/handoff/scripts/licao.py --selftest
python3 skills/handoff/scripts/check_handoff.py --selftest
python3 skills/handoff/scripts/md_para_adf.py --selftest
python3 skills/handoff/scripts/projecao.py --selftest
python3 skills/memoria/scripts/memoria.py --selftest
python3 skills/memoria/scripts/parada.py --selftest
python3 skills/memoria/scripts/semear.py --selftest
python3 skills/handoff/scripts/integracao.py --selftest
python3 skills/audit-workspace/scripts/audit_workspace.py --selftest
python3 skills/inicio-de-sessao/scripts/fila.py --selftest
python3 skills/inicio-de-sessao/scripts/config.py --selftest
python3 skills/inicio-de-sessao/scripts/contexto.py --selftest
python3 skills/inicio-de-sessao/scripts/nota.py --selftest
python3 skills/inicio-de-sessao/scripts/evidencia.py --selftest
python3 skills/inicio-de-sessao/scripts/sessao.py --selftest
python3 skills/git-guard/scripts/segredos.py --selftest
python3 skills/project-review-dotclaude/scripts/dotclaude.py --selftest
python3 skills/lote-debitos/scripts/selecionar_candidatos.py --selftest
python3 skills/doc-entregavel/scripts/tabela_cliente.py --selftest
python3 skills/gerar-diagrama/scripts/gera_excalidraw.py --selftest
python3 skills/modelo-dados/scripts/check_data_model.py --selftest
python3 skills/descoberta/scripts/questao.py --selftest
python3 skills/doc-entregavel/scripts/exporta_entregavel.py --selftest  # requires pandoc + export libs
python3 .github/scripts/versao_manifesto.py --selftest
python3 .github/scripts/inventario_selftests.py --selftest
python3 .github/scripts/inventario_skills.py --selftest
python3 .github/scripts/hooks_plugin.py --selftest
python3 .claude/hooks/guarda-imutaveis.py --selftest
python3 .claude/hooks/guarda-confidencialidade.py --selftest
python3 .claude/hooks/guarda-sessao.py --selftest
python3 skills/git-guard/scripts/guarda-git.py --selftest
python3 skills/criar-release/scripts/versao_corte.py --selftest
python3 skills/criar-release/scripts/uso_skills.py --selftest
python3 skills/release/scripts/secao_changelog.py --selftest
bash skills/git-guard/scripts/ct-pre-commit.sh .   # o hook num repo temporário; bash não tem --selftest
```

The `ci` job runs all of them — a new script missing from here and from the workflow ships with no safety net.

---

## 9. Where everything lives

The non-negotiable principle: **every piece of information has one owner.** Reference, don't copy.

| File | Owner of | Rule |
|---|---|---|
| `specs/TRUTH.md` | what is **true** today | Index + partitions in `specs/truth/` (one requirement = one heading — ADR-0034); only changes at archive time |
| `specs/_archive/` | delta history | Never touched |
| [`CHANGELOG.md`](CHANGELOG.md) | permanent history | Keep a Changelog, in PT-BR |
| `HANDOFF.md` | the **now** (generated projection) | Generated by `memoria.py indice` from the `agora-*` facts in `.claude/memory/`; `.claude/handoffs/` is frozen history, never pruned |
| `debts/` | debt, pending items and lessons | Stable `DT-NNN`/`L-NNN` IDs, one file per item; resolved items **change status, never disappear** — closed items move to `debts/_archive/`; a lesson is immutable in `debts/licoes/`; generated indexes at `DEBT.md`/`LICOES.md`; rules in `debts/README.md` — overview in [section 6](#6-the-debt-register) |
| [`docs/adrs/`](docs/adrs/) | decisions and what was discarded | Immutable after `Accepted`; changed your mind? new ADR |
| [`CLAUDE.md`](CLAUDE.md) | the repository's conventions | The AI reads it every session |
| `deps.toml` | owner → authorized copies map | Validated by script; lives only in the canonical repository, outside the public payload |

In practice: **debt doesn't become a HANDOFF comment, and decisions don't become a paragraph in the spec.**

---

## Learn more

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — how to contribute (with an English summary).
- [`CLAUDE.md`](CLAUDE.md) — this repository's conventions (release, git, clean code, tests, security) — in PT-BR.
- [`docs/adrs/`](docs/adrs/) — why each decision was made, and what was discarded along the way.
- [`skills/spec-feature/references/cycle.md`](skills/spec-feature/references/cycle.md) — the cycle in detail: each phase's input and output.
- [`CHANGELOG.md`](CHANGELOG.md) — what changed in each version.

> **The framework is applied to itself.** Every change under `skills/` goes through its own cycle — including when the change is in what the cycle says about itself.
