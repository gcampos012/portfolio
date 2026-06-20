"""
Extrator de posições e fluxos do extrato consolidado Santander Select (PDF).
Popula o schema de posicoes e fluxos definido em dados.py.
"""
import io
import re
import calendar
from datetime import date
from pathlib import Path
from typing import Union

import pandas as pd
import pdfplumber

MESES_PT = {
    "janeiro": "01", "fevereiro": "02", "março": "03", "abril": "04",
    "maio": "05", "junho": "06", "julho": "07", "agosto": "08",
    "setembro": "09", "outubro": "10", "novembro": "11", "dezembro": "12",
}

_CF_RE = re.compile(
    r"^(\d{2}/\d{2})\s+(?!SALDO)([A-ZÁÉÍÓÚÃÕÇ][^\d\n]*?)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)",
    re.MULTILINE,
)


def _parse_br(value: str) -> float:
    return float(value.strip().replace(".", "").replace(",", "."))


def _texto_pdf(source: Union[Path, bytes, io.IOBase]) -> str:
    if isinstance(source, bytes):
        source = io.BytesIO(source)
    with pdfplumber.open(source) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _mes_ref(texto: str) -> str:
    padrao = r"(" + "|".join(MESES_PT) + r")[/\s]+(\d{4})"
    m = re.search(padrao, texto, re.IGNORECASE)
    if not m:
        raise ValueError("Mês de referência não encontrado no PDF.")
    return f"{m.group(2)}-{MESES_PT[m.group(1).lower()]}"


def _sinal(descricao: str) -> int:
    return -1 if "RESGATE" in descricao.upper() else +1


def _data_cf(data_str: str, mes_ref: str) -> date:
    dia, mes_mov = int(data_str[:2]), int(data_str[3:5])
    ano, mes_ref_num = int(mes_ref[:4]), int(mes_ref[5:])
    ano = ano - 1 if mes_mov > mes_ref_num else ano
    return date(ano, mes_mov, dia)


def _cashflows(bloco: str, mes_ref: str, bmv: float, emv: float, data_ap: str | None) -> list[tuple[date, float]]:
    cfs = []
    for m in _CF_RE.finditer(bloco):
        data_str, desc, _, val_bruto, _, _ = m.groups()
        cfs.append((_data_cf(data_str, mes_ref), _parse_br(val_bruto) * _sinal(desc)))

    if bmv == 0 and emv > 0 and not any(v > 0 for _, v in cfs) and data_ap:
        d, ms, aa = int(data_ap[:2]), int(data_ap[3:5]), 2000 + int(data_ap[6:])
        cfs.append((date(aa, ms, d), emv))

    return cfs


def _processar_texto(texto: str, cliente: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    mes_ref = _mes_ref(texto)
    blocos = re.split(r"Aplica[çc][aã]o N[°º]\s+", texto)

    registros_pos, registros_flx = [], []

    for bloco in blocos[1:]:
        num_match = re.match(r"(\d+)", bloco)
        if not num_match:
            continue

        prod_match = re.search(
            r"^(.+?)\s+(\d{2}/\d{2}/\d{2})\s+([\d.,]+)\s+([\d.,]+)\s+(\d{2}/\d{2}/\d{2})",
            bloco, re.MULTILINE,
        )
        saldo_ant = re.search(
            r"SALDO ANTERIOR[¹]?\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)", bloco
        )
        saldo_at = re.search(
            r"SALDO ATUAL[¹]?\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)", bloco
        )

        bmv = _parse_br(saldo_ant.group(2)) if saldo_ant else 0.0
        emv = _parse_br(saldo_at.group(2)) if saldo_at else 0.0
        data_ap = prod_match.group(2) if prod_match else None
        ativo = prod_match.group(1).strip() if prod_match else f"APLICACAO_{num_match.group(1)}"

        cfs = _cashflows(bloco, mes_ref, bmv, emv, data_ap)

        registros_pos.append({
            "cliente": cliente,
            "mes_referencia": mes_ref,
            "fonte": "santander_pdf",
            "instituicao": "SANTANDER",
            "classe": "PÓSFIXADO",
            "ativo": ativo,
            "benef_tributario": False,
            "saldo_inicial": bmv,
            "saldo_final": emv,
        })

        for cf_date, cf_valor in cfs:
            registros_flx.append({
                "cliente": cliente,
                "mes_referencia": mes_ref,
                "instituicao": "SANTANDER",
                "ativo": ativo,
                "data": cf_date,
                "tipo": "RESGATE" if cf_valor < 0 else "APORTE",
                "valor": cf_valor,
            })

    return pd.DataFrame(registros_pos), pd.DataFrame(registros_flx)


def processar_pdf(pdf_path: Path, cliente: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lê extrato Santander a partir de um caminho de arquivo."""
    texto = _texto_pdf(pdf_path)
    return _processar_texto(texto, cliente)


def processar_pdf_bytes(data: bytes, cliente: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lê extrato Santander a partir de bytes (upload em memória)."""
    texto = _texto_pdf(data)
    return _processar_texto(texto, cliente)
