import asyncio
import xml.etree.ElementTree as ET

import httpx

from app.config import settings

_semaphore = asyncio.Semaphore(10)
_http = httpx.AsyncClient(timeout=30.0)

_RDA_BASE = "https://psis.rda.go.kr/openApi"


def _parse_xml_error(root: ET.Element) -> None:
    error_code = root.findtext(".//errorCode")
    if error_code:
        error_msg = root.findtext(".//errorMsg", "알 수 없는 오류")
        raise RuntimeError(f"농진청 API 오류 ({error_code}): {error_msg}")


def _parse_list(xml_text: str) -> tuple[int, list[dict]]:
    root = ET.fromstring(xml_text)
    _parse_xml_error(root)
    total = int(root.findtext(".//totalCount", "0"))
    items = []
    for item in root.findall(".//item"):
        entry = {}
        for child in item:
            if child.text:
                entry[child.tag] = child.text
        items.append(entry)
    return total, items


def _parse_detail(xml_text: str) -> dict:
    root = ET.fromstring(xml_text)
    _parse_xml_error(root)
    result = {}
    for child in root:
        if child.tag in ("errorCode", "errorMsg"):
            continue
        if child.text:
            result[child.tag] = child.text
    return result


async def _get(url: str, params: dict) -> str:
    async with _semaphore:
        resp = await _http.get(url, params=params)
        resp.raise_for_status()
    return resp.text


# --- SVC01: 농약등록정보 목록 조회 ---

async def search_pesticide(
    cropName: str | None = None,
    diseaseWeedName: str | None = None,
    pestiKorName: str | None = None,
    pestiBrandName: str | None = None,
    compName: str | None = None,
    useName: str | None = None,
    similarFlag: str | None = None,
    displayCount: int = 50,
) -> list[dict]:
    """농진청 SVC01 — 조건에 맞는 농약 목록 조회."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC01",
        "serviceType": "AA001",
        "displayCount": str(min(displayCount, 50)),
        "startPoint": "1",
    }
    optional = {
        "cropName": cropName,
        "diseaseWeedName": diseaseWeedName,
        "pestiKorName": pestiKorName,
        "pestiBrandName": pestiBrandName,
        "compName": compName,
        "useName": useName,
        "similarFlag": similarFlag,
    }
    for k, v in optional.items():
        if v:
            params[k] = v

    text = await _get(f"{_RDA_BASE}/service.do", params)
    _, items = _parse_list(text)
    return items


# --- SVC02: 농약등록정보 상세 조회 ---

async def get_pesticide_detail(pestiCode: str, diseaseUseSeq: str) -> dict:
    """농진청 SVC02 — 농약 상세정보 조회."""
    params = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC02",
        "pestiCode": pestiCode,
        "diseaseUseSeq": diseaseUseSeq,
    }
    text = await _get(f"{_RDA_BASE}/service.do", params)
    return _parse_detail(text)


# --- SVC03: 시험연구기관 지정현황 ---

async def search_research_agency(
    cprNm: str | None = None,
    appnReaImD: str | None = None,
    displayCount: int = 50,
) -> list[dict]:
    """농진청 SVC03 — 시험연구기관 지정현황 검색."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC03",
        "serviceType": "AA003",
        "displayCount": str(min(displayCount, 50)),
        "strtPoint": "1",
    }
    if cprNm:
        params["cprNm"] = cprNm
    if appnReaImD:
        params["appnReaImD"] = appnReaImD

    text = await _get(f"{_RDA_BASE}/researchAgencyService.do", params)
    _, items = _parse_list(text)
    return items


# --- SVC07: 농약 공정분석법 ---

async def search_analysis_method(
    gnrlNmKor: str | None = None,
    gnrlNmEng: str | None = None,
    displayCount: int = 50,
) -> list[dict]:
    """농진청 SVC07 — 농약 공정분석법 검색."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC07",
        "serviceType": "AA007",
        "displayCount": str(min(displayCount, 50)),
        "strtPoint": "1",
    }
    if gnrlNmKor:
        params["gnrlNmKor"] = gnrlNmKor
    if gnrlNmEng:
        params["gnrlNmEng"] = gnrlNmEng

    text = await _get(f"{_RDA_BASE}/hmpgContService.do", params)
    _, items = _parse_list(text)
    return items


# --- SVC08: 등록취소 농약정보 ---

async def search_cancelled_pesticide(
    pestiKorName: str | None = None,
    pestiBrandName: str | None = None,
    compName: str | None = None,
    displayCount: int = 50,
) -> list[dict]:
    """농진청 SVC08 — 등록취소 농약 목록 검색."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC08",
        "serviceType": "AA001",
        "displayCount": str(min(displayCount, 50)),
        "startPoint": "1",
    }
    if pestiKorName:
        params["pestiKorName"] = pestiKorName
    if pestiBrandName:
        params["pestiBrandName"] = pestiBrandName
    if compName:
        params["compName"] = compName

    text = await _get(f"{_RDA_BASE}/cnclAgchm.do", params)
    _, items = _parse_list(text)
    return items
