import json

from app.tools.pesticide import get_pesticide_detail, search_pesticide

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_pesticide",
            "description": "농진청 등록 농약 목록을 조건(작물명, 병해충명, 품목명, 회사명)으로 검색합니다. 모든 파라미터는 선택입니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cropName": {"type": "string", "description": "작물명 (예: 벼, 사과, 고추)"},
                    "diseaseWeedName": {"type": "string", "description": "적용 병해충명 (예: 도열병, 탄저병)"},
                    "pestiKorName": {"type": "string", "description": "농약 품목명 (예: 메프로닐)"},
                    "compName": {"type": "string", "description": "제조/수입 회사명"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_pesticide_detail",
            "description": "농약 상세정보(독성, 희석배수, 안전사용기준)를 조회합니다. search_pesticide 결과의 pestiCode와 diseaseUseSeq를 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pestiCode": {"type": "string", "description": "농약 품목 조회키 (search_pesticide 결과에서 획득)"},
                    "diseaseUseSeq": {"type": "string", "description": "병해충 상세 조회키 (search_pesticide 결과에서 획득)"},
                },
                "required": ["pestiCode", "diseaseUseSeq"],
            },
        },
    },
]

_TOOL_MAP = {
    "search_pesticide": search_pesticide,
    "get_pesticide_detail": get_pesticide_detail,
}


async def execute_tool(name: str, arguments: dict) -> str:
    """Tool 이름과 인자를 받아 실행하고, 결과를 JSON 문자열로 반환."""
    func = _TOOL_MAP.get(name)
    if func is None:
        return json.dumps({"error": f"알 수 없는 Tool: {name}"}, ensure_ascii=False)
    try:
        result = await func(**arguments)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
