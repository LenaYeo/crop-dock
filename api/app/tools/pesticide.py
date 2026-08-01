import asyncio
import xml.etree.ElementTree as ET

import httpx

from app.config import settings

_semaphore = asyncio.Semaphore(10)
_http = httpx.AsyncClient(timeout=30.0)


def _parse_list_response(xml_text: str) -> tuple[int, list[dict]]:
    """SVC01 응답 XML을 파싱하여 (totalCount, items) 반환."""
    root = ET.fromstring(xml_text)

    error_code = root.findtext(".//errorCode")
    if error_code:
        error_msg = root.findtext(".//errorMsg", "알 수 없는 오류")
        raise RuntimeError(f"농진청 API 오류 ({error_code}): {error_msg}")

    total = int(root.findtext(".//totalCount", "0"))
    items = []
    for item in root.findall(".//item"):
        entry = {}
        for child in item:
            if child.text:
                entry[child.tag] = child.text
        items.append(entry)
    return total, items


def _parse_detail_response(xml_text: str) -> dict:
    """SVC02 응답 XML을 파싱하여 dict 반환."""
    root = ET.fromstring(xml_text)

    error_code = root.findtext(".//errorCode")
    if error_code:
        error_msg = root.findtext(".//errorMsg", "알 수 없는 오류")
        raise RuntimeError(f"농진청 API 오류 ({error_code}): {error_msg}")

    result = {}
    for child in root:
        if child.tag in ("errorCode", "errorMsg"):
            continue
        if child.text:
            result[child.tag] = child.text
    return result


async def search_pesticide(
    cropName: str | None = None,
    diseaseWeedName: str | None = None,
    pestiKorName: str | None = None,
    compName: str | None = None,
) -> list[dict]:
    """농진청 SVC01 — 조건에 맞는 농약 목록 조회 (최대 20건)."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC01",
        "serviceType": "AA001",
        "displayCount": "20",
        "startPoint": "1",
    }
    if cropName:
        params["cropName"] = cropName
    if diseaseWeedName:
        params["diseaseWeedName"] = diseaseWeedName
    if pestiKorName:
        params["pestiKorName"] = pestiKorName
    if compName:
        params["compName"] = compName

    async with _semaphore:
        resp = await _http.get(settings.rda_api_url, params=params)
        resp.raise_for_status()

    _, items = _parse_list_response(resp.text)
    return items


async def get_pesticide_detail(pestiCode: str, diseaseUseSeq: str) -> dict:
    """농진청 SVC02 — 농약 상세정보 조회."""
    params = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC02",
        "pestiCode": pestiCode,
        "diseaseUseSeq": diseaseUseSeq,
    }

    async with _semaphore:
        resp = await _http.get(settings.rda_api_url, params=params)
        resp.raise_for_status()

    return _parse_detail_response(resp.text)
