"""Junta o programa, os ícones e o texto da senha num arquivo só, o instalar.sh."""
from pathlib import Path

aqui = Path(__file__).resolve().parent
partes = {n: aqui / n for n in ("local.mouse-compartilhado.policy", "mouse_compartilhado.py", "copiar_colar.py")}
partes |= {f"{n}.svg": aqui / f"icones/mouse-compartilhado-{n}-symbolic.svg" for n in ("desligado", "espera", "ligado")}
pronto = (aqui / "instalador.sh").read_text(encoding="utf-8")
for nome, arquivo in partes.items():
    texto = arquivo.read_text(encoding="utf-8")
    assert texto.endswith("\n") and "\n#<<<" not in texto, nome
    pronto += f"\n#>>> {nome}\n" + "".join(f"#|{linha}\n" for linha in texto.splitlines()) + f"#<<< {nome}\n"
(aqui.parent / "instalar.sh").write_text(pronto, encoding="utf-8")
