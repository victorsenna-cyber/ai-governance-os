#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
instalar-cli.py — instala no Claude Code deste computador a barra de consumo e o painel de agentes.

🔴 Não editar aqui. A fonte é a Governança Continuum, `90-templates/repo-cliente/ferramentas/cli/`,
e o sincronizar da Governança copia a versão nova para cá a cada rodada.

O que instala (só na pasta do usuário, `~/.claude/`; nada no repositório muda):
  1. Barra de consumo (`statusline.py`): o modelo da conversa, o % usado da janela de 5 horas e da semana,
     o limite por modelo (ex.: Fable), quando cada um zera, e os tokens gastos por modelo em 5 h e na semana.
  2. Painel de agentes (`mods/painel-lateral`): cada subagente aparece num cartão acima do prompt enquanto
     trabalha; `/painel` abre um rascunho lateral que vai para o chat.

Antes de mexer, guarda cópia do que já existe (`<arquivo>.antes-cli-<data>`). `--desfazer` volta a cópia.

Uso:
  python instalar-cli.py            instala (ou atualiza)
  python instalar-cli.py --ver      mostra o que faria, sem mudar nada
  python instalar-cli.py --desfazer volta ao que era antes da última instalação
Depois: fechar e abrir o Claude Code.

Privacidade: a barra lê o login do próprio Claude Code (`~/.claude/.credentials.json`) só para perguntar à
Anthropic o % do plano; o token nunca é gravado, mostrado nem enviado a outro endereço. Os tokens por modelo
são contados nos históricos deste computador, que não saem dele.
"""
import glob, json, os, shutil, subprocess, sys, time

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.normpath(os.path.expanduser("~/.claude"))
CONFIG = os.path.join(BASE, "settings.json")
BARRA = os.path.join(BASE, "statusline.py")
MOD = os.path.join(BASE, "mods", "painel-lateral")
SUFIXO = ".antes-cli-"
VER = "--ver" in sys.argv

for fluxo in (sys.stdout, sys.stderr):
    if hasattr(fluxo, "reconfigure"):
        fluxo.reconfigure(encoding="utf-8")


def dizer(txt):
    print(("(só mostrando) " if VER else "") + txt)


def guardar(caminho, carimbo):
    if os.path.exists(caminho) and not VER:
        destino = caminho + SUFIXO + carimbo
        (shutil.copytree if os.path.isdir(caminho) else shutil.copy2)(caminho, destino)
        return destino
    return None


def python_bom():
    """O Python que roda este script. No Windows, evita o atalho da Microsoft Store (WindowsApps), que é lento."""
    exe = sys.executable
    if "WindowsApps" in exe:
        dizer("⚠️ este Python é o atalho da Microsoft Store; a barra funciona, mas fica mais lenta. "
              "Instalar o Python de python.org e rodar de novo resolve.")
    return exe.replace("\\", "/")


def versao_cli():
    try:
        r = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=20, shell=(os.name == "nt"))
        return (r.stdout or "").strip()
    except Exception:
        return ""


def instalar():
    carimbo = time.strftime("%Y-%m-%d-%H%M")
    if not os.path.isdir(BASE):
        sys.exit("🔴 não achei a pasta ~/.claude: o Claude Code precisa estar instalado e ter sido aberto uma vez.")
    v = versao_cli()
    dizer(f"Claude Code: {v or 'versão não identificada'}")

    # 1. a barra
    c = guardar(BARRA, carimbo)
    if not VER:
        shutil.copy2(os.path.join(AQUI, "statusline.py"), BARRA)
    dizer(f"barra de consumo → {BARRA}" + (f" (a anterior ficou em {c})" if c else ""))

    # 2. o painel de agentes
    c = guardar(MOD, carimbo)
    if not VER:
        if os.path.isdir(MOD):
            shutil.rmtree(MOD)
        shutil.copytree(os.path.join(AQUI, "painel-lateral"), MOD)
    dizer(f"painel de agentes → {MOD}" + (f" (o anterior ficou em {c})" if c else ""))

    # 3. settings.json: statusLine + o painel no CLAUDE_CODE_PLUGIN_DIRS
    try:
        cfg = json.load(open(CONFIG, encoding="utf-8")) if os.path.exists(CONFIG) else {}
    except ValueError:
        sys.exit(f"🔴 {CONFIG} não é um JSON válido; nada foi mudado nele. Conserte o arquivo e rode de novo.")
    comando = f'{python_bom()} -X utf8 "{BARRA.replace(chr(92), "/")}"'
    cfg["statusLine"] = {"type": "command", "command": comando, "refreshInterval": 60}
    env = cfg.setdefault("env", {})
    atual = env.get("CLAUDE_CODE_PLUGIN_DIRS", "")
    if not atual or os.path.normcase(atual) == os.path.normcase(MOD):
        env["CLAUDE_CODE_PLUGIN_DIRS"] = MOD
    elif os.path.normcase(MOD) not in os.path.normcase(atual):
        dizer(f"⚠️ já existe outro mod em CLAUDE_CODE_PLUGIN_DIRS ({atual}); o painel não foi ligado para não "
              f"desligar o que está lá. Para ligar: acrescentar {MOD} nessa variável.")
    c = guardar(CONFIG, carimbo)
    if not VER:
        with open(CONFIG, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.write("\n")
    dizer(f"configuração → {CONFIG}" + (f" (a anterior ficou em {c})" if c else ""))

    # 4. teste: a barra responde?
    if not VER:
        r = subprocess.run([sys.executable, "-X", "utf8", BARRA], input='{"model":{"display_name":"teste"}}',
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        ok = r.returncode == 0 and "statusline:" not in (r.stdout or "")
        dizer("✅ a barra respondeu" if ok else f"⚠️ a barra não respondeu bem: {(r.stdout or r.stderr).strip()[:200]}")
    print("\nPronto. Feche e abra o Claude Code: a barra aparece embaixo, e os agentes em cartões acima do prompt."
          "\nA primeira leitura dos tokens leva até um minuto. Para voltar ao que era: python instalar-cli.py --desfazer")


def desfazer():
    feitos = 0
    for alvo in (BARRA, MOD, CONFIG):
        copias = sorted(glob.glob(alvo + SUFIXO + "*"))
        if not copias:
            continue
        ultima = copias[-1]
        if os.path.isdir(alvo):
            shutil.rmtree(alvo)
        elif os.path.exists(alvo):
            os.remove(alvo)
        (shutil.copytree if os.path.isdir(ultima) else shutil.copy2)(ultima, alvo)
        print(f"voltou: {alvo} ← {ultima}")
        feitos += 1
    for alvo in (BARRA, MOD):   # instalado sem nada antes: tira
        if not glob.glob(alvo + SUFIXO + "*") and os.path.exists(alvo):
            (shutil.rmtree if os.path.isdir(alvo) else os.remove)(alvo)
            print(f"tirado: {alvo} (não havia nada antes)")
            feitos += 1
    print("Feche e abra o Claude Code." if feitos else "Nada a desfazer.")


if __name__ == "__main__":
    desfazer() if "--desfazer" in sys.argv else instalar()
