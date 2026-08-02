import json

import pytest

from app.tools.pesticide import _parse_detail_response, _parse_list_response
from app.tools.registry import TOOL_DEFINITIONS, execute_tool

SVC01_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <totalCount>2</totalCount>
    <list>
        <item>
            <pestiCode>PC001</pestiCode>
            <diseaseUseSeq>DU001</diseaseUseSeq>
            <cropName>벼</cropName>
            <diseaseWeedName>도열병</diseaseWeedName>
            <useName>살균제</useName>
            <pestiKorName>메프로닐</pestiKorName>
            <pestiBrandName>테스트브랜드</pestiBrandName>
            <compName>테스트회사</compName>
            <dilutUnit>1000배</dilutUnit>
            <useSuittime>수확 14일전</useSuittime>
            <useNum>3회 이내</useNum>
        </item>
        <item>
            <pestiCode>PC002</pestiCode>
            <diseaseUseSeq>DU002</diseaseUseSeq>
            <cropName>벼</cropName>
            <diseaseWeedName>도열병</diseaseWeedName>
            <useName>살균제</useName>
            <pestiKorName>트리사이클라졸</pestiKorName>
            <pestiBrandName>블라스트킹</pestiBrandName>
            <compName>다른회사</compName>
            <dilutUnit>2000배</dilutUnit>
            <useSuittime>수확 21일전</useSuittime>
            <useNum>2회 이내</useNum>
        </item>
    </list>
</service>"""

SVC02_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <pestiKorName>메프로닐</pestiKorName>
    <useName>살균제</useName>
    <compName>테스트회사</compName>
    <pestiBrandName>테스트브랜드</pestiBrandName>
    <pestiEngName>mepronil</pestiEngName>
    <regCpntQnty>50%</regCpntQnty>
    <toxicGubun>Ⅲ</toxicGubun>
    <toxicName>보통독성</toxicName>
    <fishToxicGubun>Ⅱ</fishToxicGubun>
    <cropName>벼</cropName>
    <diseaseWeedName>도열병</diseaseWeedName>
    <pestiUse>다발생기 경엽처리</pestiUse>
    <dilutUnit>1000배</dilutUnit>
    <useSuittime>수확 14일전</useSuittime>
    <useNum>3회 이내</useNum>
</service>"""

ERROR_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <errorCode>ERR_101</errorCode>
    <errorMsg>인증키가 유효하지 않습니다.</errorMsg>
</service>"""


def test_parse_list_response():
    total, items = _parse_list_response(SVC01_XML)
    assert total == 2
    assert len(items) == 2
    assert items[0]["pestiCode"] == "PC001"
    assert items[0]["cropName"] == "벼"
    assert items[0]["useSuittime"] == "수확 14일전"
    assert items[1]["pestiKorName"] == "트리사이클라졸"


def test_parse_detail_response():
    result = _parse_detail_response(SVC02_XML)
    assert result["pestiKorName"] == "메프로닐"
    assert result["toxicName"] == "보통독성"
    assert result["dilutUnit"] == "1000배"
    assert result["useSuittime"] == "수확 14일전"
    assert result["useNum"] == "3회 이내"


def test_parse_error_response():
    with pytest.raises(RuntimeError, match="ERR_101"):
        _parse_list_response(ERROR_XML)


def test_parse_detail_error_response():
    with pytest.raises(RuntimeError, match="ERR_101"):
        _parse_detail_response(ERROR_XML)


def test_tool_definitions_structure():
    assert len(TOOL_DEFINITIONS) == 7
    names = [t["function"]["name"] for t in TOOL_DEFINITIONS]
    assert "search_pesticide" in names
    assert "get_pesticide_detail" in names
    detail_tool = next(t for t in TOOL_DEFINITIONS if t["function"]["name"] == "get_pesticide_detail")
    assert "pestiCode" in detail_tool["function"]["parameters"]["required"]
    assert "diseaseUseSeq" in detail_tool["function"]["parameters"]["required"]


@pytest.mark.asyncio
async def test_execute_tool_unknown():
    result = await execute_tool("nonexistent", {})
    parsed = json.loads(result)
    assert "error" in parsed
    assert "알 수 없는 Tool" in parsed["error"]
