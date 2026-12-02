#!/usr/bin/env python3
"""Núcleo puro do painel de abertura de sessão: estado de cada delta, ordem, foco e bancada.

Nada aqui toca disco, rede ou processo — a evidência chega por argumento e sai como dado.
É o que torna o `--selftest` suficiente para esta camada. As REGRAS são deste arquivo; a
SKILL.md aponta para cá e não as reescreve.

Item = delta `SIGLA/NNN`, declarada na fila do projeto (intenção e dependência, nunca status).
A fila nunca é gravada pelo painel: o estado é derivado a cada execução, e intenção ou dependência
nova entra por PR no repo dono.
`depende_de` = lista de ids `SIGLA/NNN`: texto solto vira lista de um (com alerta), outro tipo
recusa o item, e id fora do formato alerta e conta como não mergeado.
PR ou branch ligados à delta: branch com `NNN` como segmento (`feat/NNN-x`, não `dt-NNN`),
título com escopo `(NNN`, ou o campo `branch` do item.

Estado, no primeiro caso que casa:
  1. arquivo_prova na base                       → MERGED (destrava quem depende)
  2. PR aberto                                   → EM REVISÃO
  3. PR mergeado sem prova                       → EM CURSO (archive pendente)
  4. só PRs fechados sem merge                   → DIVERGENTE
  5. branch ligada com commits à frente da base  → EM CURSO
  6. todo depende_de MERGED → PRONTO PRA COMEÇAR; senão BLOQUEADO
Trava = dependência não mergeada de item não MERGED; não muda o estado.

Ordem = topológica (Kahn). Empate: dependentes diretos (desc), ordem de repos da config, id.
Ciclo: o painel não monta; lista só os nós do ciclo e, à parte, os presos a jusante.
Onda = camada topológica dos pendentes: 1 sem dependência pendente, N = 1 + maior onda das
dependências; dependência pendente fora do painel tira o item das ondas (—). A tabela sai por
MERGED, onda, fora das ondas; o Kahn desempata.
Conflito de arquivo = duas branches de itens elegíveis (pendente, com branch à frente da base e sem
PR mergeado), na mesma onda e no mesmo repo, que tocam o mesmo arquivo (`DEBT.md`, `MEMORY.md`,
`HANDOFF.md` e `CHANGELOG.md` não contam, em qualquer pasta): fica a do 1º commit fora da base mais
antigo, depois a de menos arquivos, depois o id; a outra ganha a Trava `conflito em <arquivo> com
<item>` e desce uma onda, como se dependesse da que ficou — quem depende dela desce junto. A branch
de um item é a ref ligada mais à frente da base entre as vivas: com PR mergeado, ela não conta.
Caminho crítico = cadeia mais longa de pendentes em número de itens, contando as arestas de
conflito; termina no de maior onda e volta pela dependência da onda anterior, primeira na ordem.
Sinais (coluna própria, nunca Trava: não reordenam o Próximo) = de item elegível, `aberta há N
dias` quando a data de autor do 1º commit fora da base passa de RISCO_DIAS (o rebase não a
rejuvenesce) e `N atrás da base`; todo item atrás da base entra numa linha única "Rebase no
início do dia" — recomendação, o painel nunca rebaseia.
Item = `SIGLA/NNN-<nome da pasta>` quando `arquivo_prova` ou `spec` mora em `NNN-<nome>`; senão
`SIGLA/NNN — titulo`.
Próximo = sem trava antes de com trava; depois o foco; depois DIVERGENTE > EM REVISÃO >
EM CURSO > PRONTO; depois a ordem.

Foco: texto livre vira sigla e só desempata o Próximo — nunca muda estado nem esconde item.

Bancada = worktree e branch local, no primeiro caso que casa: SUJA (mudança não commitada) >
REPRESADA (commits fora da base sem PR aberto) > LIBERÁVEL (nada fora da base, ou HEAD solto).
Branch com PR aberto e worktree na própria base não aparecem. Detalha o repo em foco e as
SUJAS de todos, com teto por repo; o resto vira contagem.

Grafo sai como nós e arestas; o renderizador é fino em cima, para que dois formatos do mesmo
grafo não divirjam.

Quadro de worktrees (`sessao.py <projeto> --worktrees`, delta-128) = uma linha por worktree de
TODOS os repos da config, só leitura. Ligação: `NNN` como segmento da branch → delta; `dt-NNN` →
DT. Tarefas `[x]/total` do tasks.md e as linhas opcionais `**Estimativa:**` / `**Ao concluir:**`
do plan.md são lidas na ref da branch; ausentes viram `—`, nunca valor inventado. Estado = o do
painel quando a delta está na fila, senão `classificar` sobre prova/PRs/ahead.
Alertas (worktree na própria base nunca alerta): ÓRFÃ (sem delta nem DT) · PARADA (sem commit há
mais de PARADA_DIAS) · MERGEADA (PR da branch mergeado, ou nada à frente da base — imprime o
`git worktree remove`, nunca executa) · SEM PLANO (delta sem uma das duas linhas).
Ordem: repos de `[fila].ordem` primeiro, depois o resto de `[repos]`; dentro do repo, a posição no
Próximo, depois delta fora da fila, DT, órfã; a worktree da base fecha o repo; empate pelo nome.
"""
from __future__ import annotations

import argparse
import datetime as dt
import heapq
import re
import sys

LIMITE_BANCADA = 6
TETO_EMBUTIDO = 20  # acima disto o diagrama embutido deixa de ser legível numa tela
FALLBACK_DIAS = 1

MERGED, REVISAO, CURSO = "MERGED", "EM REVISÃO", "EM CURSO"
PRONTO, BLOQUEADO, DIVERGENTE = "PRONTO PRA COMEÇAR", "BLOQUEADO", "DIVERGENTE"
FORA = "(fora do painel)"
ARCHIVE_PENDENTE = "archive pendente"
IGNORADOS_CONFLITO = frozenset({"DEBT.md", "MEMORY.md", "HANDOFF.md", "CHANGELOG.md"})  # projeções e o changelog: toda PR toca
PRIORIDADE = (DIVERGENTE, REVISAO, CURSO, PRONTO)  # fechar antes de começar
LIMPA_FOCO = ("sem", "nenhum", "none", "limpar", "-")
SUJA, REPRESADA, LIBERAVEL = "SUJA", "REPRESADA", "LIBERÁVEL"
PRIORIDADE_BANCADA = (SUJA, REPRESADA, LIBERAVEL)  # trabalho não salvo antes de trabalho parado
PLURAL_BANCADA = {SUJA: "sujas", REPRESADA: "represadas", LIBERAVEL: "liberáveis"}
CLASSE = {MERGED: "merged", REVISAO: "revisao", CURSO: "curso", PRONTO: "pronto",
          BLOQUEADO: "bloqueado", DIVERGENTE: "divergente", FORA: "bloqueado"}
COR = {"merged": "#c8e6c9", "revisao": "#bbdefb", "curso": "#fff9c4",
       "pronto": "#e1bee7", "bloqueado": "#eeeeee", "divergente": "#ffcdd2"}
COR_TEXTO = "#000"  # todo fill de COR é claro: sem cor fixa, o texto herda o tema e desaparece no escuro

PARADA_DIAS = 3  # worktree sem commit há mais que isto é trabalho parado, não sessão viva
RISCO_DIAS = 2  # branch aberta há mais que isto acumula conflito; idade da branch ≠ inatividade (PARADA_DIAS)
ORFA, PARADA, MERGEADA, SEM_PLANO = "ÓRFÃ", "PARADA", "MERGEADA", "SEM PLANO"
ALERTAS_WORKTREE = (ORFA, PARADA, MERGEADA, SEM_PLANO)  # ordem de impressão

RE_ID = re.compile(r"^([A-Z]+)/(\d{3})$")
RE_BRANCH_SPEC = re.compile(r"Branch:\**\s*`?([^\s`·*]+)")
RE_TAREFA = re.compile(r"^\s*[-*] \[ \] (.+)$")
RE_CHECKBOX = re.compile(r"^\s*[-*] \[([ xX])\] ")
RE_NNN = re.compile(r"(^|/)(\d{3})(-|$)")
RE_DT = re.compile(r"(^|/)dt-(\d{3})(-|$)", re.IGNORECASE)
RE_ESTIMATIVA = re.compile(r"^\*\*Estimativa:\*\*\s*(.+?)\s*$", re.MULTILINE)
RE_AO_CONCLUIR = re.compile(r"^\*\*Ao concluir:\*\*\s*(.+?)\s*$", re.MULTILINE)


# ---------- fila e estado ----------

def normalizar_deps(iid, bruto, alertas):
    """`depende_de` é lista de ids. Texto solto vira lista de um, com alerta — nunca lista de letras.
    Outro tipo recusa o item (devolve None): um "pronto pra começar" que ignora trava é pior que nenhum."""
    if bruto is None:
        return []
    if isinstance(bruto, str):
        if not bruto.strip():
            return []
        alertas.append(f"`{iid}`: `depende_de` escrito como texto — lido como [{bruto.strip()}]; escreva como lista")
        bruto = [bruto]
    if not isinstance(bruto, list):
        alertas.append(f"`{iid}`: `depende_de` não é lista ({type(bruto).__name__}) — fora da fila até corrigir")
        return None
    deps = [str(d).strip() for d in bruto]
    alertas += [f"`{iid}` depende de `{d}`, fora do formato SIGLA/NNN — conta como não mergeado"
                for d in deps if not RE_ID.match(d)]
    return deps


def validar(fila, siglas):
    """(itens aceitos, alertas). Sem `id` válido ou sem `arquivo_prova`, o item não entra.

    `siglas` são as do projeto (da config): a fila declara intenção, a config declara quem existe.
    """
    fila = fila if isinstance(fila, dict) else {}
    conhecidas = list(siglas)
    aceitos, alertas, vistos = [], [], set()
    for it in fila.get("itens") or []:
        if not isinstance(it, dict):
            alertas.append(f"entrada que não é item recusada: {it!r}")
            continue
        iid = str(it.get("id") or "").strip()
        m = RE_ID.match(iid)
        if not m or m.group(1) not in conhecidas:
            alertas.append(f"id inválido recusado: {iid!r} (esperado SIGLA/NNN com sigla em {'|'.join(conhecidas)})")
        elif not str(it.get("arquivo_prova") or "").strip():
            alertas.append(f"`{iid}` sem `arquivo_prova`: fora da fila até ganhar prova")
        elif iid in vistos:
            alertas.append(f"`{iid}` duplicado: só a primeira ocorrência vale")
        else:
            vistos.add(iid)
            deps = normalizar_deps(iid, it.get("depende_de"), alertas)
            if deps is not None:
                aceitos.append({**it, "id": iid, "repo": m.group(1), "nnn": m.group(2), "depende_de": deps})
    return aceitos, alertas


def ligado(nnn, branch, ref, titulo=""):
    """Branch/PR pertence à delta NNN: segmento `NNN` na branch, escopo `(NNN` no título, ou branch declarada."""
    if branch and ref == branch:
        return True
    if re.search(rf"(^|/){nnn}(-|$)", ref):
        return True
    return bool(re.match(rf"^[a-z]+!?\({nnn}\b", titulo))


def nome_item(it):
    """`SIGLA/NNN-<nome>` quando `arquivo_prova` ou `spec` mora numa pasta `NNN-<nome>` do próprio
    item; senão None — o render cai no `SIGLA/NNN — titulo` de sempre."""
    for caminho in (it.get("arquivo_prova"), it.get("spec")):
        m = re.search(rf"(?:^|/){it['nnn']}-([^/]+)/", str(caminho or ""))
        if m:
            return f"{it['id']}-{m.group(1)}"
    return None


def ligar_prs(nnn, branch, prs):
    return [p for p in prs if ligado(nnn, branch, p["headRefName"], p.get("title", ""))]


def ref_viva(ref, prs):
    """Ref cuja branch não tem PR mergeado. Depois do squash a branch segue "à frente" da base, e
    escolhê-la daria à delta os arquivos, a idade e o atraso de uma branch morta."""
    nome = ref.removeprefix("origin/")
    return not any(p["state"] == "MERGED" and p["headRefName"] == nome for p in prs)


def classificar(prova, prs, ahead, deps_ok):
    """(estado, PR, nota) — para no primeiro caso que casa. `prs` vem do mais recente ao mais antigo."""
    if prova:
        return MERGED, "", ""
    for estado, alvo, nota in ((REVISAO, "OPEN", ""), (CURSO, "MERGED", ARCHIVE_PENDENTE)):
        hit = [p for p in prs if p["state"] == alvo]
        if hit:
            return estado, f"#{hit[0]['number']}", nota
    if prs:
        return DIVERGENTE, f"#{prs[0]['number']}", f"PR #{prs[0]['number']} fechado sem merge e nenhum aberto"
    if ahead:
        return CURSO, "", ""
    return (PRONTO, "", "") if deps_ok else (BLOQUEADO, "", "")


def ordenar(deps, prioridade):
    """Kahn; empate por (dependentes diretos desc, prioridade(id), id). (ordem, presos); presos ≠ [] = ciclo."""
    pend = {i: {d for d in ds if d in deps} for i, ds in deps.items()}
    dependentes = {i: [j for j in deps if i in pend[j]] for i in deps}

    def chave(i):
        return (-len(dependentes[i]), prioridade(i), i)

    heap = [chave(i) for i in deps if not pend[i]]
    heapq.heapify(heap)
    ordem = []
    while heap:
        i = heapq.heappop(heap)[2]
        ordem.append(i)
        for j in dependentes[i]:
            pend[j].discard(i)
            if not pend[j]:
                heapq.heappush(heap, chave(j))
    resto = set(deps) - set(ordem)
    return ordem, no_ciclo({i: {d for d in deps[i] if d in resto} for i in resto})


def no_ciclo(pend):
    """Dos nós que o Kahn não emitiu, só os que alcançam a si mesmos pelas dependências pendentes.
    O resto só depende do ciclo: preso a jusante, não envolvido."""
    def alcanca(origem):
        vistos, pilha = set(), list(pend[origem])
        while pilha:
            n = pilha.pop()
            if n == origem:
                return True
            if n not in vistos:
                vistos.add(n)
                pilha.extend(pend.get(n, ()))
        return False
    return sorted(i for i in pend if alcanca(i))


def montar(itens, provas, evid, ordem_repos, agora=None):
    """Linhas em ordem topológica: (linhas, presos, alertas). `evid[id]` = {"prs", "ahead"} e, com
    branch à frente, {"ref", "arquivos", "primeiro", "atras"}. Sem `agora` (epoch), não há sinais.

    Item cujo repo não está em `provas` (repo fora da config) não entra; dependência nele alerta.
    """
    itens = [it for it in itens if it["id"] in provas]
    deps = {it["id"]: it["depende_de"] for it in itens}
    pos = {r: k for k, r in enumerate(ordem_repos)}
    ordem, presos = ordenar(deps, lambda i: pos.get(i.split("/")[0], len(pos)))
    if presos:
        jusante = sorted(set(deps) - set(ordem) - set(presos))
        return None, presos, [f"preso a jusante do ciclo: {', '.join(jusante)}"] if jusante else []
    por_id = {it["id"]: it for it in itens}
    linhas, alertas = [], []
    for i in ordem:
        faltam = [d for d in deps[i] if not provas.get(d)]
        for d in faltam:
            if d not in deps and RE_ID.match(d):  # id malformado já alertou na validação
                alertas.append(f"`{i}` depende de `{d}`, que não está no painel "
                               "(fora da fila ou repo fora da config) — conta como não mergeado")
        e = evid.get(i, {})
        estado, pr, nota = classificar(provas[i], e.get("prs", []), e.get("ahead", 0), not faltam)
        linhas.append({"id": i, "repo": por_id[i]["repo"], "titulo": str(por_id[i].get("titulo") or ""),
                       "nome": nome_item(por_id[i]) or "",
                       "estado": estado, "pr": pr, "nota": nota,
                       "trava": f"depende de {', '.join(faltam)}" if faltam and estado != MERGED else ""})
    feitos = {i for i in deps if provas.get(i)}
    cand = {l["id"]: {"repo": l["repo"], "arquivos": evid[l["id"]]["arquivos"], "primeiro": evid[l["id"]]["primeiro"]}
            for l in linhas if elegivel(l, evid.get(l["id"], {}))}
    extra, motivo = conflitos(deps, feitos, cand)
    ond = ondas(somar(deps, extra), feitos)
    for l in linhas:
        l["onda"] = ond.get(l["id"])
        l["conflito_com"] = sorted(extra.get(l["id"], ()))
        if l["id"] in motivo:
            l["trava"] = "; ".join(filter(None, [l["trava"], motivo[l["id"]]]))
        e = evid.get(l["id"], {})
        com_sinal = agora is not None and elegivel(l, e)
        l["sinais"], l["atras"] = (sinais(e, agora), e["atras"]) if com_sinal else ([], 0)
    fora = len(linhas) + 1  # pendente fora das ondas fecha a tabela
    linhas.sort(key=lambda l: 0 if l["estado"] == MERGED else (l["onda"] or fora))  # sort estável: Kahn desempata
    return linhas, [], alertas


def ondas(deps, feitos):
    """Onda de cada item não concluído: 1 sem dependência pendente; senão 1 + a maior onda das
    dependências pendentes do painel. Dependência pendente FORA do painel → None: não há como
    saber quando destrava, e onda 1 promete "pode rodar já". Pressupõe grafo sem ciclo."""
    memo = {}

    def onda(i):
        if i not in memo:
            alvos = [d for d in deps[i] if d not in feitos]
            if any(d not in deps for d in alvos):
                memo[i] = None
            else:
                sub = [onda(d) for d in alvos]
                memo[i] = None if None in sub else 1 + max(sub, default=0)
        return memo[i]

    return {i: onda(i) for i in deps if i not in feitos}


def somar(deps, extra):
    """Dependências declaradas mais as arestas de conflito."""
    return {i: list(ds) + sorted(extra.get(i, ())) for i, ds in deps.items()}


def elegivel(linha, e):
    """Entra no conflito, na idade e no atraso: item pendente, com branch à frente da base e sem PR
    já mergeado — depois do squash a branch segue "à frente" e acusaria conflito falso com tudo."""
    return linha["estado"] != MERGED and linha["nota"] != ARCHIVE_PENDENTE and bool(e.get("ref"))


def sinais(e, agora):
    """Idade (data de autor do 1º commit fora da base) e atraso (commits da base que a branch não tem)."""
    dias = (agora - e["primeiro"]) // 86400
    return ([f"aberta há {dias} dias"] if dias > RISCO_DIAS else []) + \
        ([f"{e['atras']} atrás da base"] if e.get("atras") else [])


def conflitos(deps, feitos, cand):
    """(arestas extra {perdedor: {vencedores}}, motivo {perdedor: texto}) para pares da mesma onda e
    do mesmo repo que tocam o mesmo arquivo. Vence o 1º commit mais antigo, depois menos arquivos,
    depois o id. Uma aresta por passada, com as ondas recalculadas antes da próxima — senão o par
    seguinte é julgado pela foto velha e liga o item a quem também já desceu. Duas da mesma onda
    nunca têm caminho entre si, e a aresta vai do anterior ao posterior nessa ordem: nenhuma fecha ciclo."""
    extra, motivo = {}, {}
    contam = {i: {x for x in c["arquivos"] if x.rsplit("/", 1)[-1] not in IGNORADOS_CONFLITO} for i, c in cand.items()}
    ordem = sorted(cand, key=lambda i: (cand[i]["primeiro"], len(cand[i]["arquivos"]), i))

    def primeiro_par(ond):
        nas_ondas = [i for i in ordem if ond.get(i)]
        for n, a in enumerate(nas_ondas):
            for b in nas_ondas[n + 1:]:
                if ond[a] == ond[b] and cand[a]["repo"] == cand[b]["repo"] and contam[a] & contam[b]:
                    return a, b, min(contam[a] & contam[b])
        return None

    while par := primeiro_par(ondas(somar(deps, extra), feitos)):
        a, b, arquivo = par
        extra.setdefault(b, set()).add(a)
        motivo[b] = f"conflito em {arquivo} com {a}"  # o último vencedor é quem explica a onda final
    return extra, motivo


def caminho_critico(linhas, itens):
    """Cadeia mais longa de itens pendentes, contada em itens (prazo mínimo da entrega).
    Termina no item de maior onda — o primeiro na ordem do painel — e volta pela dependência
    de onda imediatamente anterior, de novo a primeira na ordem: mesma fila, mesmo caminho."""
    deps = somar({it["id"]: it["depende_de"] for it in itens},
                 {l["id"]: l.get("conflito_com", ()) for l in linhas})
    pos = {l["id"]: n for n, l in enumerate(linhas)}
    onda = {l["id"]: l["onda"] for l in linhas if l.get("onda")}
    if not onda:
        return []
    cadeia = [min(onda, key=lambda i: (-onda[i], pos[i]))]
    while onda[cadeia[-1]] > 1:
        atual = cadeia[-1]
        cadeia.append(min((d for d in deps[atual] if onda.get(d) == onda[atual] - 1), key=pos.get))
    return cadeia[::-1]


def proximos(linhas, foco=()):
    """Sem trava antes de com trava; depois o foco; depois PRIORIDADE; depois a ordem topológica."""
    cands = [((bool(l["trava"]), l["repo"] not in foco, PRIORIDADE.index(l["estado"]), n), l)
             for n, l in enumerate(linhas) if l["estado"] in PRIORIDADE]
    return [l for _, l in sorted(cands, key=lambda c: c[0])]


def filtrar_painel(linhas, lib, novos):
    """MERGED só enquanto falta liberar na branch lançável, ou se entrou desde a última sessão."""
    return [l for l in linhas if l["estado"] != MERGED or lib.get(l["id"]) != "main" or l["id"] in novos]


def proxima_tarefa(texto):
    m = next((RE_TAREFA.match(l) for l in (texto or "").splitlines() if RE_TAREFA.match(l)), None)
    return m.group(1).strip() if m else ""


def semear_itens(sigla, specs):
    """`specs` = [(pasta da delta ativa, texto do spec.md ou None)] → itens da fila."""
    itens = []
    for nome, texto in specs:
        texto = texto or ""
        titulo = next((l[2:].strip() for l in texto.splitlines() if l.startswith("# ")), nome)
        m = RE_BRANCH_SPEC.search(texto)
        it = {"id": f"{sigla}/{nome[:3]}", "titulo": titulo, "spec": f"specs/{nome}/spec.md",
              "arquivo_prova": f"specs/_archive/{nome}/spec.md", "depende_de": []}
        if m:
            it["branch"] = m.group(1)
        itens.append(it)
    return itens


def ultima_sessao(carimbo, hoje):
    try:
        return dt.date.fromisoformat((carimbo or "").strip())
    except ValueError:
        return hoje - dt.timedelta(days=FALLBACK_DIAS)


# ---------- foco ----------

def normalizar_foco(texto, repos):
    """Texto livre → siglas. `repos` = {sigla: pasta}. Vazio ou palavra de limpeza → []."""
    t = (texto or "").strip().lower()
    if not t or t in LIMPA_FOCO:
        return []
    return sorted({s for s, pasta in repos.items()
                   if re.search(rf"\b{s.lower()}\b", t) or str(pasta).lstrip("_").split("-")[0].lower() in t})


def resolver_foco(arg, carimbado, repos):
    """(siglas, herdado, alerta). O argumento vence o carimbo; texto sem sigla conhecida alerta."""
    if arg is None:
        siglas = normalizar_foco(carimbado, repos)
        return siglas, bool(siglas), ""
    siglas = normalizar_foco(arg, repos)
    if not siglas and arg.strip() and arg.strip().lower() not in LIMPA_FOCO:
        return [], False, (f"foco não reconhecido em {arg!r} — use uma sigla "
                           f"({'|'.join(repos)}), o nome da pasta, ou a palavra `sem`")
    return siglas, False, ""


# ---------- bancada ----------

def classificar_bancada(e):
    """(classe, nota) de um worktree/branch; ('', '') = nada a fazer. Primeiro caso que casa."""
    if e.get("sujo") or e.get("novos"):
        partes = ([f"{e['sujo']} modificado(s)"] if e.get("sujo") else []) \
            + ([f"{e['novos']} não rastreado(s)"] if e.get("novos") else [])
        return SUJA, ", ".join(partes)
    if e.get("detached"):
        return LIBERAVEL, "HEAD solto, sem branch"
    if e.get("base"):
        return (REPRESADA, f"{e['ahead']} commit(s) da base local fora da origin") if e.get("ahead") else ("", "")
    if e.get("ahead"):
        return ("", "") if e.get("pr") else (REPRESADA, f"{e['ahead']} commit(s) fora da base, sem PR aberto")
    return LIBERAVEL, "nada fora da base"


def resumir_bancada(entradas, detalhar, limite=LIMITE_BANCADA):
    """(contagem por classe, itens a mostrar, ocultos). `detalhar` falso mostra só as SUJAS."""
    marcadas = []
    for e in entradas:
        classe, nota = classificar_bancada(e)
        if classe:
            marcadas.append({**e, "classe": classe, "nota": nota})
    contagem = {c: n for c, n in ((c, sum(m["classe"] == c for m in marcadas)) for c in PRIORIDADE_BANCADA) if n}
    mostrar = sorted(marcadas, key=lambda m: (PRIORIDADE_BANCADA.index(m["classe"]), m["nome"]))
    if not detalhar:
        mostrar = [m for m in mostrar if m["classe"] == SUJA]
    return contagem, mostrar[:limite], max(0, len(mostrar) - limite)


# ---------- worktrees ----------

def parse_worktrees(linhas):
    """[{caminho, head, branch, principal}] do `git worktree list --porcelain`; branch '' = HEAD
    solto; `principal` = o checkout principal, que o git lista primeiro."""
    atual, out = {}, []
    for l in list(linhas) + [""]:
        if l.startswith("worktree "):
            atual = {"caminho": l.split(" ", 1)[1], "head": "", "branch": "", "principal": not out}
        elif l.startswith("HEAD "):
            atual["head"] = l.split(" ", 1)[1]
        elif l.startswith("branch "):
            atual["branch"] = l.split(" ", 1)[1].removeprefix("refs/heads/")
        elif not l and atual:
            out.append(atual)
            atual = {}
    return out


def nnn_ligada(branch):
    m = RE_NNN.search(branch or "")
    return m.group(2) if m else ""


def dt_ligado(branch):
    m = RE_DT.search(branch or "")
    return f"DT-{m.group(2)}" if m else ""


def ler_plano(texto):
    """(estimativa, ao_concluir) das duas linhas opcionais do plan.md; ausente = ''."""
    e, a = RE_ESTIMATIVA.search(texto or ""), RE_AO_CONCLUIR.search(texto or "")
    return (e.group(1) if e else "", a.group(1) if a else "")


def contar_tarefas(texto):
    """(feitas, total) dos checkboxes do tasks.md; None sem arquivo ou sem checkbox — nunca 0/0."""
    if texto is None:
        return None
    marcas = [m.group(1) for m in map(RE_CHECKBOX.match, texto.splitlines()) if m]
    return (sum(m != " " for m in marcas), len(marcas)) if marcas else None


def alertas_worktree(w):
    """Rótulos de uma worktree, na ordem de ALERTAS_WORKTREE. Na própria base, nenhum."""
    if w.get("base"):
        return []
    out = []
    if not w.get("delta") and not w.get("dt"):
        out.append(ORFA)
    if w.get("dias") is not None and w["dias"] > PARADA_DIAS:
        out.append(PARADA)
    if (w.get("pr_merged") or not w.get("ahead")) and not w.get("principal"):
        out.append(MERGEADA)  # o checkout principal não sai por `worktree remove`
    if w.get("delta") and not (w.get("estimativa") and w.get("ao_concluir")):
        out.append(SEM_PLANO)
    return out


def ordenar_worktrees(ws, siglas):
    """`siglas` já na ordem final dos repos. Dentro do repo: rank do Próximo, delta fora da fila,
    DT, órfã; a worktree da base fecha; empate pelo nome."""
    pos = {s: k for k, s in enumerate(siglas)}

    def chave(w):
        grupo = 0 if w.get("rank") is not None else 1 if w.get("delta") else 2 if w.get("dt") else 3
        return (pos.get(w["repo"], len(pos)), bool(w.get("base")), grupo, w.get("rank") or 0, w["nome"])
    return sorted(ws, key=chave)


def render_worktrees(ws):
    """Alertas no topo (só o que pede ação), depois a tabela — uma linha por worktree."""
    out = []
    marcados = [(a, w) for w in ws for a in alertas_worktree(w)]
    if marcados:
        out.append("## Alertas")
        for a, w in sorted(marcados, key=lambda x: ALERTAS_WORKTREE.index(x[0])):
            linha = f"- **{a}** · {w['repo']} `{w['nome']}` [{w['branch'] or 'HEAD solto'}]"
            if a == PARADA:
                linha += f" — {w['dias']} dia(s) sem commit"
            if a == MERGEADA:
                linha += f" — pode sair: `git -C {w['raiz']} worktree remove {w['caminho']}`"
            out.append(linha)
        out.append("")
    out += ["| repo | worktree | branch | delta/DT | tarefas | estimativa | ao concluir | commit | estado |",
            "|---|---|---|---|---|---|---|---|---|"]
    for w in ws:
        t, dias = w.get("tarefas"), w.get("dias")
        out.append(f"| {w['repo']} | `{w['nome']}` | {w['branch'] or '(HEAD solto)'} "
                   f"| {w.get('delta') or w.get('dt') or '—'} | {f'{t[0]}/{t[1]}' if t else '—'} "
                   f"| {w.get('estimativa') or '—'} | {w.get('ao_concluir') or '—'} "
                   f"| {'—' if dias is None else f'{dias}d'} | {w.get('estado') or '—'} |")
    return out


# ---------- grafo ----------

def grafo(itens, linhas, merged_ocultos=()):
    """(nós, arestas). Nó = (id, repo, estado); repo vazio = dependência fora do painel.

    Dependência que o filtro do painel ocultou porque já está concluída entra como MERGED —
    nó cinza de bloqueio ali mentiria sobre a trava.
    """
    estado = {l["id"]: l["estado"] for l in linhas}
    nos = [(l["id"], l["repo"], l["estado"]) for l in linhas]
    externos = sorted({d for it in itens if it["id"] in estado for d in it["depende_de"] if d not in estado})
    nos += [(d, "", MERGED if d in merged_ocultos else FORA) for d in externos]
    arestas = [(d, it["id"]) for it in itens if it["id"] in estado for d in it["depende_de"]]
    return nos, arestas


def render_d2(nos, arestas):
    """Mesmo grafo, layout melhor: para quando o formato embutido fica ilegível de tão denso.

    Consome a MESMA estrutura do renderizador embutido — é o que impede os dois retratos do
    mesmo grafo de divergirem quando um deles for regerado e o outro não.
    """
    ident = {i: re.sub(r"[^A-Za-z0-9]", "_", i) for i, _, _ in nos}
    out = []
    for repo in dict.fromkeys(r for _, r, _ in nos if r):
        out.append(f"{repo}: {{")
        out += [f'  {ident[i]}: "{i}\\n{e}"' for i, r, e in nos if r == repo]
        out.append("}")
    out += [f'{ident[i]}: "{i}\\n{e}"' for i, r, e in nos if not r]
    for origem, destino in arestas:
        if origem in ident and destino in ident:
            a = next((f"{r}.{ident[origem]}" if r else ident[origem] for i, r, _ in nos if i == origem), ident[origem])
            b = next((f"{r}.{ident[destino]}" if r else ident[destino] for i, r, _ in nos if i == destino), ident[destino])
            out.append(f"{a} -> {b}")
    return "\n".join(out) + "\n"


def precisa_externo(quantidade_de_nos, disponivel=True, teto=TETO_EMBUTIDO):
    """Acima do teto o diagrama embutido vira emaranhado; sem o renderizador externo, porém,
    o embutido ilegível ainda é melhor que diagrama nenhum."""
    return quantidade_de_nos > teto and bool(disponivel)


def render_mermaid(nos, arestas):
    """Renderizador fino sobre (nós, arestas) — formato que o editor de notas lê nativamente."""
    ident = {i: f"n{k}" for k, (i, _, _) in enumerate(nos)}
    out = ["graph LR"]
    for repo in dict.fromkeys(r for _, r, _ in nos if r):
        out.append(f"  subgraph {repo}")
        out += [f'    {ident[i]}["{i}<br/>{e}"]:::{CLASSE.get(e, "bloqueado")}' for i, r, e in nos if r == repo]
        out.append("  end")
    out += [f'  {ident[i]}["{i}<br/>{e}"]:::{CLASSE.get(e, "bloqueado")}' for i, r, e in nos if not r]
    out += [f"  {ident[o]} --> {ident[d]}" for o, d in arestas if o in ident and d in ident]
    out += [f"  classDef {c} fill:{cor},stroke:#555,color:{COR_TEXTO}" for c, cor in COR.items()]
    return "\n".join(out)


# ---------- render do painel ----------

def render_bancada(bancada):
    """Uma linha por repo; abaixo dela o que pede ação, já podado por `resumir_bancada`."""
    out = ["## Bancada (worktrees e branches)"]
    for b in bancada:
        resumo = ", ".join(f"{n} {c.lower() if n == 1 else PLURAL_BANCADA[c]}"
                           for c, n in b["contagem"].items()) or "nada pedindo ação"
        out.append(f"- **{b['repo']}** · {b['worktrees']} worktree(s), {b['branches']} branch(es) · {resumo}")
        for m in b["itens"]:
            onde = "worktree" if m["wt"] else "branch"
            rotulo = f"`{m['nome']}`" + (f" [{m['branch']}]" if m["wt"] and not m["detached"] else "")
            out.append(f"  - {m['classe']} · {onde} {rotulo} — {m['nota']}")
        if b["ocultos"]:
            out.append(f"  - … +{b['ocultos']} sem listar — laudo por branch é a auditoria de branches")
    return out


def renderizar(titulo, hoje, desde, logs, linhas, alertas, lib, diagrama, fila, tarefa,
               bancada=(), foco=(), herdado=False, debito=(), retro=(), janela="", caminho=()):
    marca = f", foco: {'/'.join(foco)}{' (herdado)' if herdado else ''}" if foco else ""
    out = [f"# Painel {titulo} — {hoje.isoformat()} (última sessão: {desde.isoformat()}{marca})"]
    if janela:
        out.append(f"> {janela}")
    diverg = [l for l in linhas if l["estado"] == DIVERGENTE]
    if diverg or alertas:
        out.append("## ⚠️ Divergências e alertas")
        out += [f"- `{l['id']}`: {l['nota']}" for l in diverg]
        out += [f"- {a}" for a in alertas]
    out.append(f"## Desde {desde.isoformat()} nas bases")
    out += [f"- {s} {c}" for s, cs in logs for c in cs] or ["- nada entrou"]
    out += list(retro)
    out.append("## Estado agora")
    out.append("| # | Onda | Repo | Item | Estado | Liberação | PR | Trava | Sinais |\n|---|---|---|---|---|---|---|---|---|")
    for n, l in enumerate(linhas, 1):
        item = (l.get("nome") or (f"{l['id']} — {l['titulo']}" if l["titulo"] else l["id"])).replace("|", "/")
        estado = f"{l['estado']} ({l['nota']})" if l["nota"] and l["estado"] == CURSO else l["estado"]
        out.append(f"| {n} | {l.get('onda') or '—'} | {l['repo']} | {item} | {estado} | {lib.get(l['id'], '')} | "
                   f"{l['pr'] or '—'} | {l['trava'] or '—'} | {'; '.join(l.get('sinais') or []) or '—'} |")
    if caminho:
        out += ["", f"**Caminho crítico:** {' → '.join(caminho)} ({len(caminho)} {'item' if len(caminho) == 1 else 'itens'})"]
    atrasados = [l.get("nome") or l["id"] for l in linhas if l.get("atras")]
    if atrasados:  # só recomenda: o painel nunca rebaseia
        out += ["", f"**Rebase no início do dia:** {', '.join(atrasados)}"]
    if bancada:
        out += render_bancada(bancada)
    out += list(debito)
    out.append("## Grafo\n```mermaid\n" + diagrama + "\n```")
    out.append("## Próximo")
    if not linhas:
        out.append("fila vazia, precisa de spec nova")
    elif not fila:
        out.append("nada destravado: todo item pendente está BLOQUEADO")
    else:
        for k, l in enumerate(fila[:3], 1):
            linha = f"{k}. `{l.get('nome') or l['id']}` — {l['estado']}" + (f" ({l['nota']})" if l["nota"] else "") \
                + (f" · trava: {l['trava']}" if l["trava"] else "")
            if k == 1 and tarefa:
                linha += f"\n   próxima tarefa: {tarefa}"
            out.append(linha)
    return "\n".join(out)


# ---------- selftest ----------

def selftest():
    def pr(n, s, head="feat/042-x", title=""):
        return {"number": n, "state": s, "headRefName": head, "title": title}

    # ligação PR/branch ↔ delta
    assert ligado("042", None, "feat/042-plano") and ligado("042", None, "042-plano")
    assert not ligado("042", None, "fix/dt-042-x") and not ligado("042", None, "feat/0421-x")
    assert ligado("042", None, "chore/x", "docs(042): arquiva") and ligado("042", None, "y", "feat(042-plano)!: x")
    assert not ligado("042", None, "chore/x", "docs(0421): x") and ligado("042", "chore/x", "chore/x")
    assert [p["number"] for p in ligar_prs("002", None, [pr(1, "MERGED", "docs/002-spec"), pr(2, "OPEN", "fix/dt-002")])] == [1]

    # classificação, na ordem das regras
    def c(prova=False, prs=(), ahead_=0, ok=True):
        return classificar(prova, list(prs), ahead_, ok)

    assert c(prova=True, prs=[pr(1, "OPEN")])[0] == MERGED
    assert c(prs=[pr(8, "OPEN"), pr(5, "MERGED")]) == (REVISAO, "#8", "")
    assert c(prs=[pr(5, "MERGED"), pr(3, "CLOSED")]) == (CURSO, "#5", "archive pendente")
    assert c(prs=[pr(3, "CLOSED")])[0] == DIVERGENTE
    assert c(ahead_=2)[0] == CURSO
    assert c()[0] == PRONTO and c(ok=False)[0] == BLOQUEADO

    # validação: a config diz quais siglas existem
    aceitos, alertas = validar({"itens": [
        {"id": "APP/002", "arquivo_prova": "a"}, {"id": "APP-002", "arquivo_prova": "b"},
        {"id": "ZZ/001", "arquivo_prova": "c"}, {"id": "GEST/042", "arquivo_prova": " "},
        {"id": "APP/002", "arquivo_prova": "d"}, "lixo"]}, ["APP", "GEST"])
    assert [i["id"] for i in aceitos] == ["APP/002"] and len(alertas) == 5, alertas
    assert aceitos[0]["repo"] == "APP" and aceitos[0]["nnn"] == "002"

    # depende_de: texto solto vira lista de um (nunca lista de letras); id da dependência conferido
    aceitos, alertas = validar({"itens": [
        {"id": "APP/003", "arquivo_prova": "a", "depende_de": "APP/002"},
        {"id": "APP/004", "arquivo_prova": "b", "depende_de": ["app-2"]},
        {"id": "APP/005", "arquivo_prova": "c", "depende_de": {"x": 1}},
        {"id": "APP/006", "arquivo_prova": "d", "depende_de": " "},
        {"id": "APP/007", "arquivo_prova": "e", "depende_de": None},
        {"id": "APP/008", "arquivo_prova": "f", "depende_de": []}]}, ["APP"])
    assert [(i["id"], i["depende_de"]) for i in aceitos] == [
        ("APP/003", ["APP/002"]), ("APP/004", ["app-2"]), ("APP/006", []), ("APP/007", []), ("APP/008", [])]
    assert len(alertas) == 3, alertas
    assert "lido como [APP/002]" in alertas[0] and "SIGLA/NNN" in alertas[1] and "não é lista" in alertas[2]

    # ordem: dependentes desc, depois prioridade do repo, depois id
    prio = {"APP": 0, "GEST": 1}
    ordem, presos = ordenar({"GEST/001": [], "APP/001": [], "APP/002": ["GEST/001"], "GEST/002": ["GEST/001"]},
                            lambda i: prio[i.split("/")[0]])
    assert (ordem, presos) == (["GEST/001", "APP/001", "APP/002", "GEST/002"], [])
    assert ordenar({"X": ["Y"], "Y": ["X"], "Z": ["X"], "W": []}, lambda i: 0)[1] == ["X", "Y"]  # Z só depende do ciclo
    lc, pc, ac = montar(validar({"itens": [
        {"id": "APP/001", "arquivo_prova": "a", "depende_de": ["APP/002"]},
        {"id": "APP/002", "arquivo_prova": "b", "depende_de": ["APP/001"]},
        {"id": "APP/003", "arquivo_prova": "c", "depende_de": ["APP/001"]},
        {"id": "APP/004", "arquivo_prova": "d"}]}, ["APP"])[0],
        {"APP/001": False, "APP/002": False, "APP/003": False, "APP/004": False}, {}, ["APP"])
    assert lc is None and pc == ["APP/001", "APP/002"] and ac == ["preso a jusante do ciclo: APP/003"], (pc, ac)

    # montagem: trava, dependência externa/oculta, filtro por repo da config
    itens, _ = validar({"itens": [
        {"id": "GEST/001", "arquivo_prova": "a"},
        {"id": "APP/002", "arquivo_prova": "b", "depende_de": ["GEST/001"]},
        {"id": "APP/003", "arquivo_prova": "c", "depende_de": ["LIB/001"]},
        {"id": "LIB/001", "arquivo_prova": "d"},
        {"id": "DOC/001", "arquivo_prova": "e", "depende_de": ["GEST/001"]},
    ]}, ["APP", "GEST", "LIB", "DOC"])
    provas = {"GEST/001": True, "APP/002": False, "APP/003": False, "DOC/001": False}  # LIB fora da config
    linhas, presos, al = montar(itens, provas, {"APP/002": {"prs": [pr(7, "MERGED")], "ahead": 0}},
                                ["APP", "DOC", "GEST"])
    est = {l["id"]: l for l in linhas}
    # APP/003 depende de LIB/001, fora do painel: sai das ondas e fecha a tabela, depois dos de onda 1
    assert presos == [] and "LIB/001" not in est
    assert [l["id"] for l in linhas] == ["GEST/001", "APP/002", "DOC/001", "APP/003"]
    assert est["APP/002"]["estado"] == CURSO and est["APP/002"]["nota"] == "archive pendente" and est["APP/002"]["trava"] == ""
    assert est["APP/003"]["estado"] == BLOQUEADO and est["APP/003"]["trava"] == "depende de LIB/001"
    assert est["DOC/001"]["estado"] == PRONTO and len(al) == 1 and "LIB/001" in al[0]

    # ondas: camada topológica dos pendentes; dependência feita não empurra; externa pendente tira da onda
    itens_o, _ = validar({"itens": [
        {"id": "APP/001", "arquivo_prova": "a"},
        {"id": "APP/002", "arquivo_prova": "b", "depende_de": ["APP/001"]},
        {"id": "APP/003", "arquivo_prova": "c", "depende_de": ["APP/002"]},
        {"id": "APP/004", "arquivo_prova": "d"},
        {"id": "APP/005", "arquivo_prova": "e", "depende_de": ["APP/004", "APP/001"]},
        {"id": "APP/006", "arquivo_prova": "f", "depende_de": ["APP/009"]}]}, ["APP"])
    provas_o = {"APP/001": False, "APP/002": False, "APP/003": False,
                "APP/004": True, "APP/005": False, "APP/006": False}
    lo, _, _ = montar(itens_o, provas_o, {}, ["APP"])
    assert [(l["id"], l["onda"]) for l in lo] == [
        ("APP/004", None), ("APP/001", 1), ("APP/002", 2), ("APP/005", 2), ("APP/003", 3), ("APP/006", None)]
    assert [l["id"] for l in montar(itens_o[::-1], provas_o, {}, ["APP"])[0]] == [l["id"] for l in lo]  # ordem do YAML não importa
    assert ondas({"APP/001": ["LIB/009"], "APP/002": ["APP/001"]}, set()) == {"APP/001": None, "APP/002": None}  # externa herdada
    assert montar(validar({"itens": [{"id": "APP/004", "arquivo_prova": "b", "depende_de": ["app-2"]}]}, ["APP"])[0],
                  {"APP/004": False}, {}, ["APP"])[2] == []  # id malformado alerta só na validação
    assert [l["id"] for l in proximos(linhas)] == ["APP/002", "DOC/001"]
    assert [l["id"] for l in proximos(linhas, ["DOC"])] == ["DOC/001", "APP/002"]  # foco só desempata
    assert [l["id"] for l in proximos(linhas, ["LIB"])] == ["APP/002", "DOC/001"]  # foco vazio não esconde
    assert montar(validar({"itens": [{"id": "APP/001", "arquivo_prova": "x", "depende_de": ["APP/001"]}]}, ["APP"])[0],
                  {"APP/001": False}, {}, ["APP"])[1] == ["APP/001"]

    # filtro de MERGED no painel
    m1 = {"id": "GEST/001", "estado": MERGED}
    m2 = {"id": "GEST/002", "estado": MERGED}
    assert filtrar_painel([m1, m2, est["APP/002"]], {"GEST/001": "main", "GEST/002": "—"}, set()) == [m2, est["APP/002"]]
    assert filtrar_painel([m1], {"GEST/001": "main"}, {"GEST/001"}) == [m1]

    # foco: texto livre → sigla, herança e recusa
    repos = {"APP": "aplicacao", "GEST": "_gestao", "DOC": "documentos-tecnicos"}
    assert normalizar_foco("APP", repos) == ["APP"] and normalizar_foco("continua na aplicacao", repos) == ["APP"]
    assert normalizar_foco("hoje é APP e GEST", repos) == ["APP", "GEST"]
    assert normalizar_foco("documentos-tecnicos", repos) == ["DOC"]  # casa pelo nome da pasta
    assert normalizar_foco("", repos) == [] and normalizar_foco("sem", repos) == [] and normalizar_foco(None, repos) == []
    assert resolver_foco(None, "APP\n", repos) == (["APP"], True, "")
    assert resolver_foco("GEST", "APP", repos) == (["GEST"], False, "")  # argumento vence o carimbo
    assert resolver_foco("sem", "APP", repos) == ([], False, "")
    assert resolver_foco("marketing", "APP", repos)[:2] == ([], False)
    assert "não reconhecido" in resolver_foco("marketing", "", repos)[2]

    # bancada: primeiro caso que casa
    def b(**kw):
        return {"nome": kw.pop("nome", "x"), "branch": kw.pop("branch", "feat/x"),
                "wt": True, "detached": False, "base": False,
                "sujo": 0, "novos": 0, "ahead": 0, "pr": False, **kw}

    assert classificar_bancada(b(sujo=3, novos=1, ahead=9))[0] == SUJA
    assert classificar_bancada(b(sujo=0, novos=2))[1] == "2 não rastreado(s)"
    assert classificar_bancada(b(detached=True, ahead=4))[0] == LIBERAVEL
    assert classificar_bancada(b(base=True, ahead=2))[0] == REPRESADA and classificar_bancada(b(base=True))[0] == ""
    assert classificar_bancada(b(ahead=5))[0] == REPRESADA and classificar_bancada(b(ahead=5, pr=True))[0] == ""
    assert classificar_bancada(b())[0] == LIBERAVEL
    entradas = [b(nome="wt-a", sujo=2), b(nome="wt-b", ahead=3), b(nome="br-c", wt=False), b(nome="wt-d", ahead=1, pr=True)]
    contagem, itens_b, ocultos = resumir_bancada(entradas, True)
    assert contagem == {SUJA: 1, REPRESADA: 1, LIBERAVEL: 1} and [m["nome"] for m in itens_b] == ["wt-a", "wt-b", "br-c"]
    assert ocultos == 0 and resumir_bancada(entradas, True, limite=2)[2] == 1
    assert [m["nome"] for m in resumir_bancada(entradas, False)[1]] == ["wt-a"]  # fora do foco, só a suja
    assert resumir_bancada(entradas, False)[0] == contagem  # a contagem não encolhe com o foco

    # worktrees: parse do porcelain (HEAD solto não vaza para a entrada seguinte)
    porc = ["worktree /r", "HEAD aaa", "branch refs/heads/develop", "", "worktree /r/.wt/x", "HEAD bbb",
            "detached", "", "worktree /r/.wt/y", "HEAD ccc", "branch refs/heads/feat/042-x", ""]
    assert parse_worktrees(porc) == [{"caminho": "/r", "head": "aaa", "branch": "develop", "principal": True},
                                     {"caminho": "/r/.wt/x", "head": "bbb", "branch": "", "principal": False},
                                     {"caminho": "/r/.wt/y", "head": "ccc", "branch": "feat/042-x", "principal": False}]
    assert parse_worktrees([]) == []
    # ligação pela branch: NNN como segmento é delta; dt-NNN é DT, nunca delta
    assert nnn_ligada("feat/042-x") == "042" and nnn_ligada("042-x") == "042" and nnn_ligada("fix/dt-042-x") == ""
    assert nnn_ligada("feat/0421-x") == "" and nnn_ligada("") == "" and nnn_ligada(None) == ""
    assert dt_ligado("fix/dt-042-x") == "DT-042" and dt_ligado("DT-007") == "DT-007" and dt_ligado("feat/042-x") == ""
    # as duas linhas do plano: verbatim, opcionais, nunca inventadas
    assert ler_plano("**Objetivo:** x\n**Estimativa:** 3h\n**Ao concluir:** PR→develop; fecha DT-001 \n") \
        == ("3h", "PR→develop; fecha DT-001")
    assert ler_plano("**Estimativa:** 2d") == ("2d", "") and ler_plano("") == ("", "") and ler_plano(None) == ("", "")
    assert ler_plano("- **Estimativa:** 1h") == ("", "")  # só no começo da linha
    # tarefas: feitas/total; sem arquivo ou sem checkbox é None, nunca 0/0
    assert contar_tarefas("- [x] T1\n- [ ] T2\n  - [X] T3\n- texto\n") == (2, 3)
    assert contar_tarefas("# só título\n") is None and contar_tarefas(None) is None
    # alertas: ordem fixa; na base nunca

    def w(**kw):
        return {"repo": "APP", "nome": "wt", "caminho": "/r/wt", "raiz": "/r", "branch": "feat/042-x", "base": False,
                "delta": "APP/042", "dt": "", "tarefas": (1, 3), "estimativa": "3h", "ao_concluir": "PR",
                "dias": 1, "ahead": 2, "pr_merged": False, "estado": CURSO, "rank": 0, **kw}

    assert alertas_worktree(w()) == []
    assert alertas_worktree(w(branch="feat/x", delta="")) == [ORFA]
    assert alertas_worktree(w(branch="fix/dt-001-x", delta="", dt="DT-001")) == []
    assert alertas_worktree(w(dias=PARADA_DIAS)) == [] and alertas_worktree(w(dias=PARADA_DIAS + 1)) == [PARADA]
    assert alertas_worktree(w(ahead=0)) == [MERGEADA] and alertas_worktree(w(pr_merged=True)) == [MERGEADA]
    assert alertas_worktree(w(ahead=0, principal=True)) == []  # checkout principal numa feature: sem remoção
    assert alertas_worktree(w(estimativa="")) == [SEM_PLANO] and alertas_worktree(w(ao_concluir="")) == [SEM_PLANO]
    assert alertas_worktree(w(branch="feat/x", delta="", dias=9, ahead=0)) == [ORFA, PARADA, MERGEADA]
    assert alertas_worktree(w(branch="develop", base=True, delta="", dias=30, ahead=0)) == []
    # ordem: siglas na ordem dada, resto depois; rank, delta fora da fila, DT, órfã; base fecha
    ws = [w(repo="DS", nome="d1", rank=None), w(nome="base", branch="develop", base=True, delta="", rank=None),
          w(nome="orfa", delta="", rank=None), w(nome="r1", rank=1), w(nome="r0"),
          w(nome="dt", delta="", dt="DT-001", rank=None), w(nome="fora", rank=None), w(repo="GEST", nome="g")]
    assert [x["nome"] for x in ordenar_worktrees(ws, ["APP", "GEST"])] == ["r0", "r1", "fora", "dt", "orfa", "base", "g", "d1"]
    # render: alertas no topo com o comando de remoção impresso, tabela com `—` no que falta
    r = "\n".join(render_worktrees([w(nome="r0"), w(nome="m", ahead=0, tarefas=None, estimativa="", dias=None)]))
    assert r.startswith("## Alertas\n- **MERGEADA** · APP `m` [feat/042-x] — pode sair: `git -C /r worktree remove /r/wt`")
    assert "- **SEM PLANO** · APP `m`" in r and "| APP | `r0` | feat/042-x | APP/042 | 1/3 | 3h | PR | 1d | EM CURSO |" in r
    assert "| APP | `m` | feat/042-x | APP/042 | — | — | PR | — | EM CURSO |" in r
    assert render_worktrees([w()])[0].startswith("| repo |")  # sem alerta, sem seção

    # grafo: dado primeiro, render depois
    nos, arestas = grafo(itens, linhas)
    assert ("APP/002", "APP", CURSO) in nos and ("LIB/001", "", FORA) in nos
    assert ("GEST/001", "APP/002") in arestas and ("LIB/001", "APP/003") in arestas
    nos_ocultos, _ = grafo(itens, linhas, merged_ocultos={"LIB/001"})
    assert ("LIB/001", "", MERGED) in nos_ocultos  # dependência concluída não vira nó de bloqueio
    # os dois renderizadores comem a mesma estrutura: é o que os impede de divergir
    d = render_d2(nos, arestas)
    assert "APP: {" in d and 'n_a_m_e' not in d
    assert 'GEST_001: "GEST/001\\nMERGED"' in d and "GEST.GEST_001 -> APP.APP_002" in d
    assert 'LIB_001: "LIB/001\\n(fora do painel)"' in d  # nó externo fica fora de subgrafo
    assert precisa_externo(21) and not precisa_externo(20)
    assert not precisa_externo(21, disponivel=False)  # sem o binário, o embutido serve
    g = render_mermaid(nos, arestas)
    assert "subgraph APP" in g and 'n0["GEST/001' in g and "n0 --> n1" in g
    assert f'["LIB/001<br/>{FORA}"]:::bloqueado' in g
    assert '["LIB/001<br/>MERGED"]:::merged' in render_mermaid(*grafo(itens, linhas, {"LIB/001"}))
    # nenhuma classe sai sem cor de texto: fill claro sem `color` fica ilegível no tema escuro
    assert all(f",color:{COR_TEXTO}" in l for l in g.splitlines() if l.strip().startswith("classDef"))
    assert len([l for l in g.splitlines() if l.strip().startswith("classDef")]) == len(COR)

    # semente e tarefa
    app_md = "# delta-002 — ingestao\n\nEstado: proposta · Branch: feat/002-ingestao · Perfil: completo\n"
    gest_md = "# Delta 042 — plano\n\n> **Status:** proposta · **Branch:** `chore/plano` · **Data:** x\n"
    s = semear_itens("APP", [("002-ingestao", app_md), ("043-sem-spec", None)]) + semear_itens("GEST", [("042-dot", gest_md)])
    assert [x["id"] for x in s] == ["APP/002", "APP/043", "GEST/042"]
    assert s[0]["branch"] == "feat/002-ingestao" and "branch" not in s[1] and s[2]["branch"] == "chore/plano"
    assert s[0]["arquivo_prova"] == "specs/_archive/002-ingestao/spec.md" and s[1]["titulo"] == "043-sem-spec"
    assert validar({"itens": s}, ["APP", "GEST"])[1] == []
    assert proxima_tarefa("- [x] T1 feito\n  - [ ] T2 — parser (dep: T1) · arquivos: a.py\n- [ ] T3") == "T2 — parser (dep: T1) · arquivos: a.py"
    assert proxima_tarefa("- [x] tudo\n") == "" and proxima_tarefa(None) == ""

    # última sessão pelo carimbo
    hoje = dt.date(2026, 9, 13)
    assert ultima_sessao("2026-09-10\n", hoje) == dt.date(2026, 9, 10)
    assert ultima_sessao("", hoje) == dt.date(2026, 9, 12) and ultima_sessao("lixo", hoje) == dt.date(2026, 9, 12)

    # caminho crítico: cadeia mais longa de pendentes, por número de itens, determinística
    assert caminho_critico(lo, itens_o) == ["APP/001", "APP/002", "APP/003"]
    assert caminho_critico([], []) == []
    rc = renderizar("P", hoje, hoje, [], lo, [], {}, "", [], "", caminho=caminho_critico(lo, itens_o))
    assert "**Caminho crítico:** APP/001 → APP/002 → APP/003 (3 itens)" in rc
    assert "|\n\n**Caminho crítico:**" in rc  # sem linha em branco, o GFM lê a linha como mais uma da tabela
    itens_e, _ = validar({"itens": [
        {"id": "GEST/001", "arquivo_prova": "a"}, {"id": "APP/001", "arquivo_prova": "b"},
        {"id": "APP/002", "arquivo_prova": "c", "depende_de": ["GEST/001", "APP/001"]},
        {"id": "GEST/002", "arquivo_prova": "d", "depende_de": ["GEST/001"]}]}, ["APP", "GEST"])
    le, _, _ = montar(itens_e, {i["id"]: False for i in itens_e}, {}, ["APP", "GEST"])
    assert caminho_critico(le, itens_e) == ["GEST/001", "APP/002"]  # empate: o primeiro na ordem, na ponta e na volta
    assert "Caminho crítico" not in renderizar("P", hoje, hoje, [], [], [], {}, "", [], "")

    # branch com PR já mergeado (squash) segue "à frente" mas não é mais a delta: fora da coleta por branch
    mortos = [{"number": 1, "state": "MERGED", "headRefName": "docs/147-x", "title": ""}]
    assert not ref_viva("origin/docs/147-x", mortos) and not ref_viva("docs/147-x", mortos)
    assert ref_viva("feat/147-x", mortos) and ref_viva("docs/147-x", [{**mortos[0], "state": "OPEN"}])

    # conflito de arquivo: na mesma onda, fica a branch mais antiga; a outra desce uma onda
    def ev_(arqs, primeiro, prs=()):
        return {"prs": list(prs), "ahead": 1, "ref": "r", "arquivos": arqs, "primeiro": primeiro, "atras": 0}
    itens_c, _ = validar({"itens": [{"id": f"APP/00{n}", "arquivo_prova": "p"} for n in (1, 2, 3, 4)]
                         + [{"id": "APP/005", "arquivo_prova": "p", "depende_de": ["APP/002"]},
                            {"id": "GEST/001", "arquivo_prova": "p"}]}, ["APP", "GEST"])
    provas_c = {i["id"]: False for i in itens_c}
    evid_c = {"APP/001": ev_(["a.py", "CHANGELOG.md", ".claude/memory/MEMORY.md"], 100), "APP/002": ev_(["a.py"], 200, prs=[{"number": 7, "state": "OPEN", "headRefName": "r", "title": ""}]),
              "APP/003": ev_(["a.py", "b.py"], 300), "APP/004": ev_([".claude/memory/MEMORY.md", "CHANGELOG.md"], 50),
              "GEST/001": ev_(["a.py"], 10)}
    lc_, _, _ = montar(itens_c, provas_c, evid_c, ["APP", "GEST"])
    oc = {l["id"]: l for l in lc_}
    assert [oc[i]["onda"] for i in ("APP/001", "APP/002", "APP/003", "APP/005")] == [1, 2, 3, 3]  # cascata e dependente
    assert oc["APP/004"]["onda"] == 1 and oc["GEST/001"]["onda"] == 1  # MEMORY.md ignorado; outro repo não conflita
    assert oc["APP/002"]["trava"] == "conflito em a.py com APP/001" and oc["APP/002"]["conflito_com"] == ["APP/001"]
    assert oc["APP/003"]["trava"] == "conflito em a.py com APP/002"  # empurrada duas vezes: cita quem explica a onda 3
    assert caminho_critico(lc_, itens_c) == ["APP/001", "APP/002", "APP/003"]  # MUDA R250: conta o conflito
    assert [l["id"] for l in proximos(lc_)][:2] == ["APP/001", "APP/004"]  # empurrado conta como travado: EM REVISÃO viria antes
    # empate no 1º commit: menos arquivos fica; PR MERGED (archive pendente) fica fora
    evid_e = {"APP/001": ev_(["a.py", "b.py"], 100), "APP/002": ev_(["a.py"], 100),
              "APP/003": ev_(["a.py"], 1, prs=[{"number": 9, "state": "MERGED", "headRefName": "r", "title": ""}]) | {"atras": 3}}
    le_ = {l["id"]: l for l in montar(itens_c, provas_c, evid_e, ["APP", "GEST"])[0]}
    assert le_["APP/002"]["onda"] == 1 and le_["APP/001"]["onda"] == 2 and le_["APP/003"]["onda"] == 1
    # cadeia: A cede só para quem ficou; C, que conflita só com B (que desceu), fica na onda 1
    itens_k, _ = validar({"itens": [{"id": f"APP/00{n}", "arquivo_prova": "p"} for n in (1, 2, 3)]}, ["APP"])
    lk = {l["id"]: l for l in montar(itens_k, {i["id"]: False for i in itens_k},
                                     {"APP/001": ev_(["x.py"], 100), "APP/002": ev_(["x.py", "y.py"], 200),
                                      "APP/003": ev_(["y.py"], 300)}, ["APP"])[0]}
    assert [lk[i]["onda"] for i in ("APP/001", "APP/002", "APP/003")] == [1, 2, 1], lk

    # sinais: idade pela data de autor do 1º commit, atraso pela base; nada para PR MERGED
    dia = 86400
    assert sinais({"primeiro": 0, "atras": 0}, 3 * dia) == ["aberta há 3 dias"]
    assert sinais({"primeiro": 0, "atras": 0}, 2 * dia) == []  # 2 dias não passa de RISCO_DIAS
    assert sinais({"primeiro": 0, "atras": 4}, dia) == ["4 atrás da base"]
    ls_, _, _ = montar(itens_c, provas_c, evid_e | {"APP/004": ev_(["z"], 0) | {"atras": 2}}, ["APP", "GEST"], agora=5 * dia)
    os_ = {l["id"]: l for l in ls_}
    assert os_["APP/004"]["sinais"] == ["aberta há 5 dias", "2 atrás da base"] and os_["APP/003"]["sinais"] == []
    rs = renderizar("P", hoje, hoje, [], ls_, [], {}, "", proximos(ls_), "")
    assert "| Trava | Sinais |" in rs and "aberta há 5 dias; 2 atrás da base |" in rs
    assert "\n\n**Rebase no início do dia:** APP/004\n" in rs and rs.count("Rebase no início do dia") == 1  # APP/003 (PR MERGED, 3 atrás) fica fora
    assert "Rebase" not in renderizar("P", hoje, hoje, [], lo, [], {}, "", [], "")

    # nome do item: a pasta da delta identifica o item; sem pasta, o título de sempre
    assert nome_item({"id": "LAB/146", "nnn": "146",
                      "arquivo_prova": "specs/_archive/146-fila-em-ondas-para-paralelizar/spec.md"}) == "LAB/146-fila-em-ondas-para-paralelizar"
    assert nome_item({"id": "LAB/146", "nnn": "146", "arquivo_prova": "docs/x.md", "spec": "specs/146-y/spec.md"}) == "LAB/146-y"
    assert nome_item({"id": "LAB/146", "nnn": "146", "arquivo_prova": "specs/_archive/1460-z/spec.md"}) is None
    itens_n, _ = validar({"itens": [{"id": "APP/007", "titulo": "delta-007 — x",
                                     "arquivo_prova": "specs/_archive/007-x-para-y/spec.md"}]}, ["APP"])
    ln, _, _ = montar(itens_n, {"APP/007": False}, {}, ["APP"])
    rn = renderizar("P", hoje, hoje, [], ln, [], {}, "", proximos(ln), "")
    assert "| APP/007-x-para-y |" in rn and "delta-007" not in rn and "1. `APP/007-x-para-y`" in rn

    # render
    banc = [{"repo": "APP", "contagem": contagem, "itens": itens_b, "ocultos": 2, "worktrees": 3, "branches": 1}]
    r = renderizar("Projeto X", hoje, dt.date(2026, 9, 12), [("APP", ["abc feat: x"])], linhas, al,
                   {"GEST/001": "main"}, g, proximos(linhas), "T22 — carga", banc, ["APP"], True,
                   retro=["### Também desde então", "- handoff: APP/H_x.md"], janela="Janela: 5 sessões")
    assert "# Painel Projeto X — 2026-09-13" in r and "foco: APP (herdado)" in r
    assert "| 2 | 1 | APP | APP/002 | EM CURSO (archive pendente) |" in r and "1. `APP/002`" in r
    assert "próxima tarefa: T22" in r and "Divergências" in r and "- APP abc feat: x" in r
    assert "## Bancada" in r and "3 worktree(s), 1 branch(es)" in r and "1 suja, 1 represada, 1 liberável" in r
    assert "> Janela: 5 sessões" in r and "### Também desde então" in r and "- handoff: APP/H_x.md" in r
    assert "SUJA · worktree `wt-a` [feat/x] — 2 modificado(s)" in r and "+2 sem listar" in r
    assert "fila vazia, precisa de spec nova" in renderizar("P", hoje, hoje, [], [], [], {}, "", [], "")
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true", help="valida as funções puras deste módulo")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
