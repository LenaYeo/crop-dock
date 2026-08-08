import json

from app.tools.knowledge import search_knowledge
from app.tools.pesticide import (
    get_pesticide_detail,
    search_analysis_method,
    search_cancelled_pesticide,
    search_pesticide,
    search_research_agency,
)
from app.tools.store_data import get_customer_sales, get_inventory, get_sales_summary, search_customer

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_pesticide",
            "description": "농진청 등록 농약 목록을 조건(작물명, 병해충명, 품목명, 상표명, 회사명, 용도)으로 검색합니다. 모든 파라미터는 선택입니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cropName": {"type": "string", "description": "작물명 (예: 벼, 사과, 고추)"},
                    "diseaseWeedName": {"type": "string", "description": "적용 병해충명 (예: 도열병, 탄저병)"},
                    "pestiKorName": {"type": "string", "description": "농약 품목명 (예: 메프로닐)"},
                    "pestiBrandName": {"type": "string", "description": "농약 상표명"},
                    "compName": {"type": "string", "description": "제조/수입 회사명"},
                    "useName": {"type": "string", "description": "용도 (예: 살균제, 살충제, 제초제)"},
                    "similarFlag": {"type": "string", "enum": ["Y", "N"], "description": "병해충 유사도 검색 여부 (Y: 유사 병해충 포함)"},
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
    {
        "type": "function",
        "function": {
            "name": "search_customer",
            "description": "매장 고객을 이름 또는 연락처로 검색합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "고객 이름 (부분 일치)"},
                    "mobile": {"type": "string", "description": "연락처 (부분 일치)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_sales",
            "description": "특정 고객의 구매 이력과 외상 현황을 조회합니다. search_customer 결과의 customer_code를 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_code": {"type": "string", "description": "고객 코드 (search_customer 결과에서 획득)"},
                    "start_date": {"type": "string", "description": "조회 시작일 (YYYY-MM-DD, 선택)"},
                    "end_date": {"type": "string", "description": "조회 종료일 (YYYY-MM-DD, 선택)"},
                },
                "required": ["customer_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_summary",
            "description": "기간별 매출 요약을 조회합니다. 일별(day) 또는 월별(month)로 그룹화할 수 있습니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "조회 시작일 (YYYY-MM-DD)"},
                    "end_date": {"type": "string", "description": "조회 종료일 (YYYY-MM-DD)"},
                    "group_by": {"type": "string", "enum": ["day", "month"], "description": "그룹화 단위 (기본: day)"},
                },
                "required": ["start_date", "end_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_inventory",
            "description": "매장 재고 현황을 조회합니다. 재고 부족(5개 이하) 품목을 경고 표시합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string", "description": "품목명 (부분 일치, 선택)"},
                    "category": {"type": "string", "description": "분류 (살균제, 살충제, 제초제 등, 선택)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_cancelled_pesticide",
            "description": "등록취소된 농약 목록을 검색합니다. 고객이 가져온 농약이 등록취소 되었는지 확인할 때 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pestiKorName": {"type": "string", "description": "농약 품목명"},
                    "pestiBrandName": {"type": "string", "description": "농약 상표명"},
                    "compName": {"type": "string", "description": "제조/수입 회사명"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_research_agency",
            "description": "농약 시험연구기관 지정현황을 검색합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cprNm": {"type": "string", "description": "기관명"},
                    "appnReaImD": {"type": "string", "description": "지정분야"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_analysis_method",
            "description": "농약 공정분석법을 검색합니다. 농약 성분의 분석 방법을 확인할 때 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "gnrlNmKor": {"type": "string", "description": "일반명(한글)"},
                    "gnrlNmEng": {"type": "string", "description": "일반명(영문)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "농약관리법, PLS 규정, 병해충 방제 가이드, 매장 메모 등 지식 베이스를 검색합니다. 자연어 질문으로 관련 문서를 찾습니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "검색할 자연어 질문 (예: 벼 도열병 방제 방법)"},
                    "doc_type": {
                        "type": "string",
                        "enum": ["regulation", "guide", "memo"],
                        "description": "문서 유형 필터 (선택. regulation=법규, guide=방제가이드, memo=매장메모)",
                    },
                },
                "required": ["query"],
            },
        },
    },
]

# store_id가 필요한 Tool 목록
_STORE_TOOLS = {"search_customer", "get_customer_sales", "get_sales_summary", "get_inventory", "search_knowledge"}

_TOOL_MAP = {
    "search_pesticide": search_pesticide,
    "get_pesticide_detail": get_pesticide_detail,
    "search_cancelled_pesticide": search_cancelled_pesticide,
    "search_research_agency": search_research_agency,
    "search_analysis_method": search_analysis_method,
    "search_customer": search_customer,
    "get_customer_sales": get_customer_sales,
    "get_sales_summary": get_sales_summary,
    "get_inventory": get_inventory,
    "search_knowledge": search_knowledge,
}


async def execute_tool(name: str, arguments: dict, store_id: int | None = None) -> str:
    """Tool 이름과 인자를 받아 실행하고, 결과를 JSON 문자열로 반환."""
    func = _TOOL_MAP.get(name)
    if func is None:
        return json.dumps({"error": f"알 수 없는 Tool: {name}"}, ensure_ascii=False)
    try:
        if name in _STORE_TOOLS:
            if store_id is None:
                return json.dumps({"error": "매장 인증이 필요합니다."}, ensure_ascii=False)
            result = await func(store_id=store_id, **arguments)
        else:
            result = await func(**arguments)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
