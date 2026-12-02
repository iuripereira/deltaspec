#!/usr/bin/env python3
"""Hooks de sessão (delta-083): escrita com outra sessão viva no mesmo checkout+branch
pede confirmação.

Faz cumprir o "1 sessão = 1 branch" que até aqui era só prosa. Cinco colisões até
2026-08-16 (uma com perda real de edições) estão na `debts/LICOES.md`, e em 2026-08-20
o checkout principal foi trocado de branch por baixo de outras sessões duas vezes numa
hora com quatro sessões vivas.

**`ask`, nunca `deny`** — decisão do Iuri registrada no DT-071: o custo de um falso
positivo travando a sessão é maior que o do aviso ignorável.

Quatro modos num script só:
  --registrar       SessionStart · grava o registro desta sessão
  --encerrar        SessionEnd   · apaga o registro desta sessão
  (sem flag)        PreToolUse   · decide sobre a escrita
  sessoes [--json]  terminal     · lista as sessões vivas, sem ler stdin (delta-113)

Os três hooks vêm do `hooks/hooks.json` do plugin (delta-113) — neste repo, também do
`.claude/settings.json` até a release; rodar em dobro grava e apaga o mesmo arquivo.

Degradação graciosa em todos (RNF2): sem git, sem diretório gravável, JSON corrompido
ou input inesperado → exit 0 em silêncio. O hook nunca derruba a sessão.
"""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

# Registro mais velho que isto é resíduo de sessão que morreu sem SessionEnd, não
# sessão viva. Varrer o diretório a cada escrita para limpar custaria I/O em caminho
# quente; o TTL silencia o órfão sem esse custo.
SESSAO_TTL_HORAS = 12
FORMATO_HORA = "%Y-%m-%dT%H:%M:%S"


def dir_estado() -> Path:
    """Diretório do registro de sessões: sempre o do usuário, `~/.claude/deltaspec/sessoes/`.

    Não honra `CLAUDE_PLUGIN_DATA` (delta-113): o registro também é lido fora de hook — pelo
    `sessoes` e pelo `integracao.py` —, onde a variável não existe, e um diretório que só o
    hook enxerga deixaria a listagem vazia. É de **usuário**, não de projeto, de propósito: a
    colisão que interessa cruza worktrees do mesmo repositório, e cada worktree tem um
    CLAUDE_PROJECT_DIR diferente.

    Espelhada em `dir_sessoes()` de skills/memoria/scripts/parada.py (delta-137), que lê
    o `iniciado` daqui para medir "nesta sessão" — mudou aqui, mude lá.
    """
    return Path.home() / ".claude" / "deltaspec" / "sessoes"


def chave_do_checkout(checkout: str) -> str:
    """Nome de arquivo estável para um checkout — hash, não o caminho.

    O caminho tem barra e acento e vira nome ilegal; o hash é curto, estável e não
    escreve o layout de disco de ninguém dentro do diretório de estado.
    """
    return hashlib.sha1(checkout.encode("utf-8")).hexdigest()[:16]


def minutos_vivos(reg: dict, agora: datetime):
    """Idade em minutos de um registro vivo; None se ilegível, no futuro ou além do TTL.

    Definição única de "sessão viva": o PreToolUse (`decidir`) e a listagem (`sessoes`) passam aqui.
    """
    try:
        iniciado = datetime.strptime(reg.get("iniciado", ""), FORMATO_HORA)
    except (ValueError, TypeError):
        return None
    minutos = int((agora - iniciado).total_seconds() // 60)
    return None if minutos > SESSAO_TTL_HORAS * 60 or minutos < 0 else minutos


def formatar_idade(minutos: int) -> str:
    return ("menos de 1 min" if minutos < 1
            else f"{minutos} min" if minutos < 60
            else f"{minutos // 60} h {minutos % 60} min")


def decidir(checkout: str, branch: str, agora: datetime, registros: list, id_atual: str):
    """Decisão pura: outra sessão viva no mesmo checkout+branch → dict de `ask`; senão None.

    Separada do I/O para o --selftest exercitá-la sem harness, sem git e sem relógio —
    é o que torna os seis casos testáveis.
    """
    for reg in registros:
        if reg.get("session_id") == id_atual:
            continue  # a própria sessão nunca se bloqueia
        if reg.get("checkout") != checkout or reg.get("branch") != branch:
            continue
        minutos = minutos_vivos(reg, agora)
        if minutos is None:
            continue  # ilegível, no futuro ou resíduo de sessão morta sem SessionEnd
        idade = formatar_idade(minutos)
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": (
                    f"outra sessão viva há {idade} no mesmo checkout e na branch "
                    f"'{branch}' — duas sessões no mesmo working tree já custaram edições. "
                    f"Isole com `claude --worktree`, ou confirme se você sabe que é seguro"
                ),
            }
        }
    return None


def git(*args):
    """stdout do git, ou None quando não há git/repositório — degrada como o C7."""
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True)
    except (FileNotFoundError, OSError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def checkout_do_alvo(caminho: str):
    """(checkout, branch) do repositório que contém o **caminho-alvo da escrita**.

    Pelo alvo e nunca pelo cwd: guard por cwd bloquearia a escrita legítima de uma
    sessão que trabalha numa worktree diferente daquela em que foi aberta.
    """
    if not caminho:
        return None, None
    dono = Path(caminho).parent
    while not dono.exists() and dono != dono.parent:
        dono = dono.parent
    raiz = git("-C", str(dono), "rev-parse", "--show-toplevel")
    if not raiz:
        return None, None
    return raiz, git("-C", raiz, "rev-parse", "--abbrev-ref", "HEAD")


def le_registros(destino: Path) -> list:
    """Todos os registros vivos no diretório de estado; arquivo ilegível é pulado."""
    if not destino.is_dir():
        return []
    fora = []
    for arq in destino.glob("*.json"):
        try:
            reg = json.loads(arq.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, ValueError, OSError):
            continue
        if isinstance(reg, dict):
            fora.append(reg)  # JSON válido que não é objeto derrubaria o reg.get do decidir
    return fora


def caminho_do_registro(destino: Path, checkout: str, id_sessao: str) -> Path:
    return destino / f"{chave_do_checkout(checkout)}-{id_sessao[:12]}.json"


def registrar(entrada: dict) -> int:
    id_sessao = entrada.get("session_id", "")
    raiz = git("rev-parse", "--show-toplevel")
    if not (id_sessao and raiz):
        return 0
    destino = dir_estado()
    try:
        destino.mkdir(parents=True, exist_ok=True)
        caminho_do_registro(destino, raiz, id_sessao).write_text(json.dumps({
            "session_id": id_sessao,
            "checkout": raiz,
            "branch": git("-C", raiz, "rev-parse", "--abbrev-ref", "HEAD") or "",
            "iniciado": datetime.now().strftime(FORMATO_HORA),
        }), encoding="utf-8")
    except OSError:
        return 0  # diretório não gravável: o hook se cala, a sessão segue
    return 0


def encerrar(entrada: dict) -> int:
    id_sessao = entrada.get("session_id", "")
    raiz = git("rev-parse", "--show-toplevel")
    if not (id_sessao and raiz):
        return 0
    try:
        caminho_do_registro(dir_estado(), raiz, id_sessao).unlink(missing_ok=True)
    except OSError:
        pass
    return 0


def avaliar(entrada: dict) -> int:
    checkout, branch = checkout_do_alvo((entrada.get("tool_input") or {}).get("file_path", ""))
    if not (checkout and branch):
        return 0
    veredito = decidir(checkout, branch, datetime.now(),
                       le_registros(dir_estado()), entrada.get("session_id", ""))
    if veredito:
        print(json.dumps(veredito))
    return 0


def sessoes_vivas(registros: list, agora: datetime) -> list:
    """Registros vivos com checkout, da sessão mais velha para a mais nova — contrato do `sessoes --json`."""
    vivas = []
    for reg in registros:
        minutos = minutos_vivos(reg, agora)
        if minutos is None or not reg.get("session_id") or not reg.get("checkout"):
            continue
        vivas.append({"session_id": reg["session_id"], "checkout": reg["checkout"],
                      "branch": reg.get("branch", ""), "iniciado": reg["iniciado"],
                      "idade_min": minutos, "idade": formatar_idade(minutos)})
    return sorted(vivas, key=lambda s: (-s["idade_min"], s["session_id"]))


def cmd_sessoes(como_json: bool) -> int:
    """`sessoes`: uma linha por sessão viva (checkout · branch · idade), silêncio sem nenhuma."""
    vivas = sessoes_vivas(le_registros(dir_estado()), datetime.now())
    if como_json:
        print(json.dumps(vivas, ensure_ascii=False))
    else:
        for s in vivas:
            print(f"{s['checkout']} · {s['branch']} · {s['idade']}")
    return 0


def selftest() -> int:
    agora = datetime(2026, 8, 24, 12, 0, 0)
    viva = [{"session_id": "outra", "branch": "feat/x", "checkout": "/repo",
             "iniciado": "2026-08-24T11:30:00"}]

    d = decidir("/repo", "feat/x", agora, viva, "minha")
    assert d and d["hookSpecificOutput"]["permissionDecision"] == "ask", d
    razao = d["hookSpecificOutput"]["permissionDecisionReason"]
    assert "30 min" in razao, f"idade do registro não foi reportada: {razao}"
    assert "worktree" in razao, f"a saída sugerida não foi oferecida: {razao}"
    # "há 0 min" lê mal na hora em que o aviso mais aparece: sessão aberta agora
    recem = [{**viva[0], "iniciado": "2026-08-24T12:00:00"}]
    razao_recem = decidir("/repo", "feat/x", agora, recem, "minha")["hookSpecificOutput"]["permissionDecisionReason"]
    assert "menos de 1 min" in razao_recem, razao_recem

    assert decidir("/repo", "feat/x", agora, viva, "outra") is None, "a própria sessão não se bloqueia"
    assert decidir("/repo", "feat/y", agora, viva, "minha") is None, "branch diferente é livre"
    assert decidir("/outro", "feat/x", agora, viva, "minha") is None, "checkout diferente é livre"
    assert decidir("/repo", "feat/x", agora, [], "minha") is None, "sem registro, silêncio"

    velha = [{**viva[0], "iniciado": "2026-08-20T11:30:00"}]
    assert decidir("/repo", "feat/x", agora, velha, "minha") is None, "registro além do TTL não avisa"
    ilegivel = [{**viva[0], "iniciado": "ontem de manhã"}]
    assert decidir("/repo", "feat/x", agora, ilegivel, "minha") is None, "registro ilegível não vira bloqueio"
    # relógio do sistema para trás entre duas sessões: idade negativa não é sessão viva
    futuro = [{**viva[0], "iniciado": "2026-08-24T13:00:00"}]
    assert decidir("/repo", "feat/x", agora, futuro, "minha") is None, "registro no futuro não avisa"

    # limite exato do TTL: 12 h ainda vale, 12 h e 1 min não
    no_limite = [{**viva[0], "iniciado": "2026-08-24T00:00:00"}]
    assert decidir("/repo", "feat/x", agora, no_limite, "minha") is not None, "12 h exatas ainda é sessão viva"
    passou = [{**viva[0], "iniciado": "2026-08-23T23:59:00"}]
    assert decidir("/repo", "feat/x", agora, passou, "minha") is None, "acima do TTL não avisa"

    assert avaliar({}) == 0, "input sem tool_input sai 0 em silêncio"
    assert avaliar({"tool_input": {"file_path": ""}}) == 0, "caminho vazio sai 0"
    assert chave_do_checkout("/a") != chave_do_checkout("/b"), "checkouts distintos, chaves distintas"
    assert chave_do_checkout("/a") == chave_do_checkout("/a"), "a chave é estável"

    # sessões vivas (R4): ordem da mais velha para a mais nova, mesmo corte do decidir()
    regs = [{"session_id": "nova", "checkout": "/r", "branch": "b", "iniciado": "2026-08-24T11:55:00"},
            {"session_id": "velha", "checkout": "/r", "branch": "main", "iniciado": "2026-08-24T09:00:00"},
            {"session_id": "morta", "checkout": "/r", "branch": "b", "iniciado": "2026-08-23T23:00:00"},
            {"session_id": "ruim", "checkout": "/r", "branch": "b", "iniciado": "ontem"},
            {"session_id": "futura", "checkout": "/r", "branch": "b", "iniciado": "2026-08-24T13:00:00"},
            {"session_id": "sem-checkout", "branch": "b", "iniciado": "2026-08-24T11:50:00"}]
    vivas = sessoes_vivas(regs, agora)
    assert [s["session_id"] for s in vivas] == ["velha", "nova"], vivas
    assert vivas[0]["idade"] == "3 h 0 min" and vivas[1]["idade_min"] == 5, vivas
    assert set(vivas[0]) == {"session_id", "checkout", "branch", "iniciado", "idade_min", "idade"}
    assert sessoes_vivas([], agora) == []
    assert formatar_idade(0) == "menos de 1 min" and formatar_idade(59) == "59 min" and formatar_idade(61) == "1 h 1 min"

    # I/O real: registrar/encerrar/le_registros contra disco de verdade, num HOME
    # descartável — nunca o real, para não colidir com sessão viva de verdade.
    tmp = tempfile.mkdtemp()
    originais = {k: os.environ.get(k) for k in ("HOME", "CLAUDE_PLUGIN_DATA")}
    try:
        os.environ["HOME"] = tmp
        os.environ["CLAUDE_PLUGIN_DATA"] = str(Path(tmp) / "dados-do-plugin")
        assert dir_estado() == Path(tmp) / ".claude" / "deltaspec" / "sessoes", \
            "CLAUDE_PLUGIN_DATA não pode mudar o diretório (delta-113)"

        def saida_de(como_json: bool) -> str:
            buf = io.StringIO()
            with redirect_stdout(buf):
                assert cmd_sessoes(como_json) == 0
            return buf.getvalue()

        assert saida_de(False) == "" and json.loads(saida_de(True)) == [], "sem sessão: silêncio e []"
        entrada = {"session_id": "selftest-io"}
        assert registrar(entrada) == 0
        assert registrar(entrada) == 0  # hook local + hook do plugin na mesma sessão
        registros = le_registros(dir_estado())
        assert sum(r.get("session_id") == "selftest-io" for r in registros) == 1, "rodar em dobro duplicou"
        assert [s["session_id"] for s in json.loads(saida_de(True))] == ["selftest-io"]
        assert " · " in saida_de(False) and saida_de(False).count("\n") == 1

        (dir_estado() / "corrompido.json").write_text("{isto não é json", encoding="utf-8")
        (dir_estado() / "lista.json").write_text("[]", encoding="utf-8")
        registros = le_registros(dir_estado())
        assert all(isinstance(r, dict) for r in registros), "JSON que não é objeto entrou no registro"
        assert any(r.get("session_id") == "selftest-io" for r in registros), \
            "JSON corrompido vizinho derrubou a leitura dos demais"
        assert decidir("/x", "b", datetime.now(), registros, "outra") is None

        # sessoes num terminal: não lê stdin. O stdin do filho fica aberto e nunca é fechado;
        # se o comando o lesse, travaria e o wait(timeout=5) reprovaria. A saída vai para
        # arquivo, e não para pipe, para o selftest não travar junto num filho travado.
        saida_arq = Path(tmp) / "saida-sessoes.json"
        with open(saida_arq, "w", encoding="utf-8") as f:
            proc = subprocess.Popen([sys.executable, __file__, "sessoes", "--json"],
                                    stdin=subprocess.PIPE, stdout=f)
            try:
                assert proc.wait(timeout=5) == 0, "sessoes saiu com erro"
            finally:
                proc.kill()
        assert json.loads(saida_arq.read_text(encoding="utf-8"))[0]["session_id"] == "selftest-io", \
            "sessoes num terminal não pode esperar stdin"

        assert encerrar(entrada) == 0
        registros = le_registros(dir_estado())
        assert not any(r.get("session_id") == "selftest-io" for r in registros), "encerrar não apagou"

        # diretório não gravável: HOME aponta para dentro de um arquivo comum, então
        # mkdir(parents=True) estoura OSError — registrar/encerrar devem engolir e sair 0.
        arquivo_comum = Path(tmp) / "nao-e-diretorio"
        arquivo_comum.write_text("x", encoding="utf-8")
        os.environ["HOME"] = str(arquivo_comum)
        assert registrar(entrada) == 0, "diretório não gravável deveria degradar em silêncio"
        with redirect_stdout(io.StringIO()):
            assert cmd_sessoes(True) == 0, "diretório não gravável: sessoes sai 0"
    finally:
        for k, v in originais.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)

    print("guarda-sessao selftest: OK (39 casos — ask, própria sessão, branch, checkout, "
          "TTL nos dois lados do limite, registro ilegível e futuro, degradação, sessoes em "
          "texto e --json sem ler stdin, I/O real de registrar em dobro/encerrar/leitura com "
          "JSON corrompido ou não objeto e diretório não gravável, caminho fixo)")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if sys.argv[1:2] == ["sessoes"]:
        return cmd_sessoes("--json" in sys.argv[2:])  # nunca lê stdin: roda no terminal
    try:
        entrada = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError, OSError):
        return 0  # input inesperado: silêncio, nunca bloqueia a sessão
    if "--registrar" in sys.argv:
        return registrar(entrada)
    if "--encerrar" in sys.argv:
        return encerrar(entrada)
    return avaliar(entrada)


if __name__ == "__main__":
    sys.exit(main())
