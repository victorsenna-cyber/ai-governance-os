"""teste_sincronizar_cliente_args.py — o sincronizar.py do repo-cliente (90-templates/repo-cliente/ferramentas/) não ignora argumento
desconhecido: --help sai 0 com o uso, flag desconhecida sai 2, e nenhum dos dois commita nem publica. Sem rede: função isolada + repositório git descartável sem remoto."""
import importlib.util, os, shutil, subprocess, sys, tempfile
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
AQUI = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "90-templates", "repo-cliente", "ferramentas")
SCRIPT = os.path.join(FONTE, "sincronizar.py")
falhas = []
def ok(cond, msg):
    if not cond: falhas.append(msg)

spec = importlib.util.spec_from_file_location("sincronizar_cliente_t", SCRIPT); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
v = m.validar_argv
for args in ([], ["--hook"], ["--sem-push"], ["-m", "sync (operador): 01/01/2026 12:00"], ["-m", "x", "--autor", "Continuum", "--sem-push"], ["-m", "--help"]):
    ok(v(args)[0] is None, f"válido recusado: {args}")
for args in (["--help"], ["-h"], ["--sem-push", "--help"]):
    ok(v(args)[0] == 0 and "uso:" in v(args)[1], f"help não sai 0: {args}")
for args in (["--bogus"], ["--sem-pussh"], ["--publicar-servicos"], ["-x"], ["solta"], ["-m"], ["--autor"], ["--hook", "--bogus"]):
    c, t = v(args); ok(c == 2 and "uso:" in t, f"desconhecido não sai 2: {args} -> {c}")

tmp = tempfile.mkdtemp()
try:
    fer = os.path.join(tmp, "ferramentas"); shutil.copytree(FONTE, fer, ignore=shutil.ignore_patterns("__pycache__"))
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp, capture_output=True, text=True)
    g("init", "-q", "-b", "main"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    open(os.path.join(tmp, "a.txt"), "w").write("a"); g("add", "-A"); g("commit", "-qm", "base")
    open(os.path.join(tmp, "novo.txt"), "w").write("sujo")
    roda = lambda *a: subprocess.run([sys.executable, "-X", "utf8", os.path.join(fer, "sincronizar.py"), *a], cwd=tmp, capture_output=True, text=True, timeout=120)
    antes = g("rev-parse", "HEAD").stdout
    for args, cod in ((("--help",), 0), (("-h",), 0), (("--bogus",), 2), (("--sem-pussh",), 2)):
        r = roda(*args)
        ok(r.returncode == cod, f"{args}: saiu {r.returncode}, esperado {cod}")
        ok("uso:" in (r.stdout + r.stderr), f"{args}: sem o uso impresso")
        ok(g("rev-parse", "HEAD").stdout == antes, f"{args}: COMMITOU")
        ok("novo.txt" in g("status", "--porcelain").stdout, f"{args}: mexeu no índice")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("✅ teste_sincronizar_cliente_args: validar_argv + descartável (--help 0, desconhecido 2, git intocado)" if not falhas else "❌ " + " | ".join(falhas))
sys.exit(1 if falhas else 0)
