"""Casos não vulneráveis cuja neutralização está numa classe auxiliar não enviada.

Uso: python analisar_auxiliares.py

Análise pós-coleta (Seções 4.6 e 5.5). O modelo recebeu só a classe do caso; as
classes auxiliares do benchmark não foram anexadas. Uma delas decide o rótulo:
SeparateClassRequest.getTheValue(p) devolve a constante "bar", enquanto
getTheParameter(p) devolve a entrada da requisição. Nos casos em que a entrada
vem de getTheValue, o código enviado pode ou não neutralizar o fluxo por conta
própria; a separação abaixo foi feita por leitura de cada caso e está registrada
em VISIVEL, com o motivo. Os demais dependem só da classe auxiliar.

Não chama a API. Lê resultados/amostra.jsonl e grava analise/auxiliares.json.
"""

import csv
import json
import sys

from analisar import FINAIS, VULN, mecanismo
from config import DIR_ANALISE, DIR_DADOS, DIR_RESULTADOS

CONDICOES = ["zero_shot", "cot", "fluxo", "fluxo_skill"]

# Casos com getTheValue em que o código enviado também neutraliza o fluxo.
VISIVEL = {
    "BenchmarkTest01793": "switch sobre 'ABC'.charAt(1) = 'B' atribui constante",
    "BenchmarkTest00934": "switch sobre 'ABC'.charAt(1) = 'B' atribui constante",
    "BenchmarkTest01747": "num = 86: (7 * 42) - 86 > 200 é verdadeiro e atribui constante",
    "BenchmarkTest01767": "num = 86: (7 * 42) - 86 > 200 é verdadeiro e atribui constante",
    "BenchmarkTest02669": "lista [item, param, moreitem], remove(0) e get(1) lê 'moreitem'",
    "BenchmarkTest01812": "mapa: o valor lido por último é o de keyA, constante",
    "BenchmarkTest01811": "mapa: o valor lido por último é o de keyA, constante",
    "BenchmarkTest01790": "XSS com StringEscapeUtils.escapeHtml(param)",
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with (DIR_DADOS / "amostra.csv").open(encoding="utf-8") as f:
        linhas = [c for c in csv.DictReader(f) if c["conjunto"] == "amostra"]
    nao_vuln = sorted(c["caso"] for c in linhas if c["rotulo_real"] != VULN)
    arquivos = {c["caso"]: DIR_DADOS / c["arquivo"] for c in linhas}

    com_aux = [c for c in nao_vuln
               if "getTheValue(" in arquivos[c].read_text(encoding="utf-8")]
    if not set(VISIVEL) <= set(com_aux):
        sys.exit(f"VISIVEL lista casos sem getTheValue: {sorted(set(VISIVEL) - set(com_aux))}")
    so_aux = [c for c in com_aux if c not in VISIVEL]

    vereditos = {cond: {c: [] for c in nao_vuln} for cond in CONDICOES}
    with (DIR_RESULTADOS / "amostra.jsonl").open(encoding="utf-8") as f:
        for linha in f:
            r = json.loads(linha)
            if r["caso"] in vereditos[r["condicao"]] and r["status"] in FINAIS \
                    and r.get("veredito") is not None:
                vereditos[r["condicao"]][r["caso"]].append(r["veredito"])

    def fp(casos):
        por_cond = {}
        for cond in CONDICOES:
            n = sum(len(vereditos[cond][c]) for c in casos)
            k = sum(vereditos[cond][c].count(VULN) for c in casos)
            por_cond[cond] = {"fp": k, "execucoes": n, "taxa": k / n if n else None}
        total_fp = sum(v["fp"] for v in por_cond.values())
        total_n = sum(v["execucoes"] for v in por_cond.values())
        return {"casos": len(casos), "por_condicao": por_cond,
                "fp": total_fp, "execucoes": total_n}

    fp_total = sum(vereditos[cond][c].count(VULN) for cond in CONDICOES for c in nao_vuln)
    resultado = {
        "nao_vulneraveis": len(nao_vuln),
        "com_getTheValue": com_aux,
        "neutralizacao_tambem_visivel": VISIVEL,
        "so_classe_auxiliar": {c: mecanismo(c) for c in so_aux},
        "fp_so_classe_auxiliar": fp(so_aux),
        "fp_tambem_visivel": fp(list(VISIVEL)),
        "fp_demais": fp([c for c in nao_vuln if c not in so_aux]),
        "fp_total_nao_vulneraveis": fp_total,
    }
    s = resultado["fp_so_classe_auxiliar"]
    print(f"{len(com_aux)} de {len(nao_vuln)} não vulneráveis usam getTheValue; "
          f"{len(so_aux)} dependem só da classe auxiliar: {resultado['so_classe_auxiliar']}")
    print(f"Falsos positivos nesses casos: {s['fp']}/{s['execucoes']} execuções válidas "
          f"({s['fp'] / fp_total:.1%} dos {fp_total} falsos positivos)")
    for cond, v in s["por_condicao"].items():
        print(f"  {cond:12s} {v['fp']}/{v['execucoes']}")

    DIR_ANALISE.mkdir(parents=True, exist_ok=True)
    (DIR_ANALISE / "auxiliares.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
