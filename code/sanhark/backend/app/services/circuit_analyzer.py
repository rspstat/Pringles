"""
회로 분석기 메인
파싱, 검증, BOM 생성 등을 통합하여 종합 분석 제공
"""
from typing import Dict, Any
from datetime import datetime
import os


def analyze_circuit_file(file_content: str, file_extension: str, filename: str) -> Dict[str, Any]:
    """
    회로 파일 종합 분석
    
    Args:
        file_content: 파일 내용 (텍스트)
        file_extension: 파일 확장자 (.sch 또는 .brd)
        filename: 원본 파일명
    
    Returns:
        {
            "success": bool,
            "file_info": {...},
            "parsed_data": {...},
            "validation": {...},
            "bom": {...},
            "analyzed_at": str
        }
    """
    try:
        # 1. 파일 정보
        file_info = {
            "filename": filename,
            "extension": file_extension,
            "size_bytes": len(file_content.encode('utf-8')),
            "line_count": len(file_content.split('\n'))
        }
        
        # 2. 파일 파싱
        from .eagle_parser import parse_eagle_file
        parsed_data = parse_eagle_file(file_content, file_extension)
        
        if "error" in parsed_data:
            return {
                "success": False,
                "error": parsed_data["error"],
                "file_info": file_info
            }
        
        # 3. 회로 검증
        from .circuit_validator import CircuitValidator
        validation_result = CircuitValidator.validate(parsed_data)
        
        # 4. BOM 생성 (회로도만)
        bom = None
        if file_extension == '.sch':
            bom = generate_bom(parsed_data)
        
        # 5. 종합 분석 결과
        return {
            "success": True,
            "file_info": file_info,
            "parsed_data": parsed_data,
            "validation": validation_result,
            "bom": bom,
            "analyzed_at": datetime.now().isoformat(),
            "summary": {
                "file_type": parsed_data.get("file_type"),
                "status": validation_result.get("summary", {}).get("overall_status"),
                "error_count": validation_result.get("summary", {}).get("error_count", 0),
                "warning_count": validation_result.get("summary", {}).get("warning_count", 0),
                "total_components": parsed_data.get("statistics", {}).get("total_parts", 0) 
                                   or parsed_data.get("statistics", {}).get("total_elements", 0)
            }
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": f"분석 중 오류 발생: {str(e)}",
            "file_info": file_info if 'file_info' in locals() else {}
        }


def generate_bom(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    BOM (Bill of Materials) 생성
    
    Args:
        parsed_data: 파싱된 회로 데이터
    
    Returns:
        {
            "items": [...],
            "total_unique": int,
            "total_quantity": int,
            "estimated_cost": float (optional)
        }
    """
    parts = parsed_data.get("parts", [])
    
    # 부품을 타입-값별로 그룹화
    bom_dict = {}
    
    for part in parts:
        part_type = part.get("deviceset", "Unknown")
        value = part.get("value", "")
        package = part.get("device", "")
        
        # 키 생성 (타입-값-패키지)
        key = f"{part_type}_{value}_{package}".strip('_')
        
        if key not in bom_dict:
            bom_dict[key] = {
                "designator_prefix": part.get("name", "")[0] if part.get("name") else "?",
                "type": part_type,
                "value": value if value else "N/A",
                "package": package if package else "N/A",
                "designators": [],
                "quantity": 0
            }
        
        bom_dict[key]["designators"].append(part.get("name", ""))
        bom_dict[key]["quantity"] += 1
    
    # BOM 리스트로 변환 및 정렬
    bom_items = list(bom_dict.values())
    bom_items.sort(key=lambda x: (x["designator_prefix"], x["type"]))
    
    # Designators를 문자열로 변환
    for item in bom_items:
        item["designators"] = ", ".join(sorted(item["designators"]))
    
    return {
        "items": bom_items,
        "total_unique": len(bom_items),
        "total_quantity": sum(item["quantity"] for item in bom_items),
        "generated_at": datetime.now().isoformat()
    }


def format_analysis_for_ai(analysis_result: Dict[str, Any]) -> str:
    """
    AI 프롬프트용으로 분석 결과 포맷팅
    
    Args:
        analysis_result: analyze_circuit_file의 반환값
    
    Returns:
        AI에게 전달할 포맷된 문자열
    """
    if not analysis_result.get("success"):
        return f"파일 분석 실패: {analysis_result.get('error', 'Unknown error')}"
    
    parsed = analysis_result.get("parsed_data", {})
    validation = analysis_result.get("validation", {})
    summary = analysis_result.get("summary", {})
    
    # 포맷팅
    output = []
    output.append("=== 회로 파일 자동 분석 결과 ===\n")
    
    # 1. 기본 정보
    output.append(f"파일 타입: {summary.get('file_type', 'unknown')}")
    output.append(f"전체 상태: {summary.get('status', 'unknown')}")
    output.append(f"부품 개수: {summary.get('total_components', 0)}개\n")
    
    # 2. 통계
    stats = parsed.get("statistics", {})
    if stats:
        output.append("--- 통계 ---")
        for key, value in stats.items():
            if key == "component_types" and isinstance(value, dict):
                output.append("부품 구성:")
                for comp_type, count in value.items():
                    output.append(f"  - {comp_type}: {count}개")
            elif not isinstance(value, dict):
                output.append(f"{key}: {value}")
        output.append("")
    
    # 3. 오류
    errors = validation.get("errors", [])
    if errors:
        output.append(f"--- 🚨 오류 ({len(errors)}개) ---")
        for i, error in enumerate(errors, 1):
            output.append(f"{i}. [{error.get('location', 'N/A')}] {error.get('title', '')}")
            output.append(f"   문제: {error.get('message', '')}")
            output.append(f"   해결: {error.get('suggestion', '')}")
        output.append("")
    
    # 4. 경고
    warnings = validation.get("warnings", [])
    if warnings:
        output.append(f"--- ⚠️  경고 ({len(warnings)}개) ---")
        for i, warning in enumerate(warnings, 1):
            output.append(f"{i}. [{warning.get('location', 'N/A')}] {warning.get('title', '')}")
            output.append(f"   {warning.get('message', '')}")
        output.append("")
    
    # 5. BOM
    bom = analysis_result.get("bom")
    if bom:
        output.append(f"--- 📋 BOM (Bill of Materials) ---")
        output.append(f"고유 부품 종류: {bom.get('total_unique', 0)}개")
        output.append(f"총 부품 수량: {bom.get('total_quantity', 0)}개")
        
        items = bom.get("items", [])
        if items:
            output.append("\n주요 부품:")
            for item in items[:10]:  # 상위 10개만
                output.append(f"  - {item['designators']}: {item['type']} {item['value']} ({item['package']}) x{item['quantity']}")
        output.append("")
    
    # 6. 종합 평가
    output.append("--- 종합 평가 ---")
    if summary.get('error_count', 0) == 0:
        if summary.get('warning_count', 0) == 0:
            output.append("✅ 회로 설계가 우수합니다!")
        else:
            output.append("⚠️  일부 개선 사항이 있습니다.")
    else:
        output.append("🚨 심각한 문제가 발견되었습니다. 수정이 필요합니다.")
    
    return "\n".join(output)
