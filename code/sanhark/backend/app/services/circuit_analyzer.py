"""
회로 분석기 메인
파싱, 검증, BOM 생성, KiCad ERC 통합
"""
from typing import Dict, Any
from datetime import datetime 
import os
from .design_quality_scorer import calculate_design_quality
from .circuit_graph_analyzer import analyze_circuit_graph


def analyze_circuit_file(file_content: str, file_extension: str, filename: str, file_path: str = None) -> Dict[str, Any]:
    """
    회로 파일 종합 분석 (EAGLE + KiCad 지원)
    
    Args:
        file_content: 파일 내용 (텍스트)
        file_extension: 파일 확장자
        filename: 원본 파일명
    
    Returns:
        {
            "success": bool,
            "file_info": {...},
            "parsed_data": {...},
            "validation": {...},
            "kicad_erc": {...},  # KiCad ERC 결과 (있는 경우)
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
        
        # 2. 파일 포맷에 따라 파서 선택
        ext_lower = file_extension.lower()
        
        if ext_lower in ['.kicad_sch', '.kicad_pcb', 'kicad_sch', 'kicad_pcb']:
            # KiCad 파일
            from .kicad_parser import parse_kicad_file
            parsed_data = parse_kicad_file(file_content, ext_lower)
        elif ext_lower in ['.sch', '.brd']:
            # EAGLE 파일
            from .eagle_parser import parse_eagle_file
            parsed_data = parse_eagle_file(file_content, ext_lower)
        else:
            return {
                "success": False,
                "error": f"지원하지 않는 파일 형식: {file_extension}",
                "file_info": file_info
            }
        
        if "error" in parsed_data:
            return {
                "success": False,
                "error": parsed_data["error"],
                "file_info": file_info
            }
        
        # 3. 회로 검증
        from .circuit_validator import CircuitValidator
        validation_result = CircuitValidator.validate(parsed_data, file_path=file_path)
        
        # 4. KiCad ERC 실행 (KiCad 파일인 경우)
        kicad_erc_result = None
        if ext_lower in ['.kicad_sch', '.kicad_pcb', 'kicad_sch', 'kicad_pcb']:
            kicad_erc_result = run_kicad_erc_from_content(file_content, ext_lower, filename)
            
            # ERC 결과를 validation에 병합
            if kicad_erc_result and kicad_erc_result.get("success"):
                validation_result = merge_erc_with_validation(validation_result, kicad_erc_result)
        
        bom = None
        if ext_lower in ['.sch', '.kicad_sch', 'kicad_sch']:
            bom = generate_bom(parsed_data)
        
        # 🆕 그래프 분석 (회로도 + PCB 모두 지원) - 검증 데이터와 함께
        graph_analysis = None
        # SCH 파일 또는 PCB 파일이면 그래프 분석 수행
        if ext_lower in ['.sch', '.kicad_sch', 'kicad_sch', '.kicad_pcb', 'kicad_pcb']:
            graph_analysis = analyze_circuit_graph(
                parsed_data,
                validation_data=validation_result.get("validation", validation_result)
            )
        
        # 품질 점수 계산
        quality_score = calculate_design_quality({
            "success": True,
            "validation": validation_result,
            "parsed_data": parsed_data,
            "bom": bom
        })
        
        # 6. 종합 분석 결과
        error_count = validation_result.get("summary", {}).get("error_count", 0)
        warning_count = validation_result.get("summary", {}).get("warning_count", 0)
        
        return {
            "success": True,
            "file_info": file_info,
            "parsed_data": parsed_data,
            "validation": validation_result,
            "kicad_erc": kicad_erc_result,
            "bom": bom,
            "graph_analysis": graph_analysis,  # 🆕 추가
            "quality_score": quality_score,
            "statistics": parsed_data.get("statistics", {}),  # 최상위 레벨에도 통계 추가
            "analyzed_at": datetime.now().isoformat(),
            "summary": {
                "file_type": parsed_data.get("file_type"),
                "format": parsed_data.get("format", "eagle"),
                "status": validation_result.get("summary", {}).get("overall_status"),
                "error_count": error_count,
                "warning_count": warning_count,
                "total_components": parsed_data.get("statistics", {}).get("total_parts", 0) 
                                   or parsed_data.get("statistics", {}).get("total_elements", 0),
                "quality_grade": quality_score.get("grade"),
                "quality_score": quality_score.get("total_score")
            }
        }
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": f"분석 중 오류 발생: {str(e)}",
            "file_info": file_info if 'file_info' in locals() else {}
        }


def run_kicad_erc_from_content(content: str, file_extension: str, filename: str) -> Dict[str, Any]:
    """
    파일 내용으로 KiCad ERC 실행
    """
    try:
        from .kicad_erc_service import get_kicad_service, is_kicad_available
        
        if not is_kicad_available():
            return {
                "success": False,
                "error": "KiCad CLI가 설치되어 있지 않습니다",
                "available": False
            }
        
        service = get_kicad_service()
        
        # 확장자에 따라 ERC 또는 DRC 실행
        if 'sch' in file_extension.lower():
            result = service.run_erc_from_content(content, filename)
        else:
            # PCB는 DRC - 임시 파일 필요
            import tempfile
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.kicad_pcb', delete=False, encoding='utf-8'
            ) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            
            result = service.run_drc(tmp_path)
            os.unlink(tmp_path)
        
        result["available"] = True
        return result
    
    except ImportError:
        return {
            "success": False,
            "error": "kicad_erc_service 모듈을 찾을 수 없습니다",
            "available": False
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"KiCad ERC 실행 오류: {str(e)}",
            "available": False
        }


def merge_erc_with_validation(validation: Dict[str, Any], erc_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    KiCad ERC 결과를 validation 결과에 병합
    """
    if not erc_result.get("success"):
        return validation
    
    # ERC violations를 우리 형식으로 변환
    erc_errors = []
    erc_warnings = []
    
    violations = erc_result.get("violations", [])
    
    # sheets에서 violations 추출 (KiCad 9 형식)
    sheets = erc_result.get("sheets", [])
    for sheet in sheets:
        sheet_path = sheet.get("path", "/")
        for v in sheet.get("violations", []):
            converted = convert_erc_violation(v, sheet_path)
            if converted:
                if converted["severity"] == "error":
                    erc_errors.append(converted)
                else:
                    erc_warnings.append(converted)
    
    # 기존 validation에 추가
    validation["errors"] = validation.get("errors", []) + erc_errors
    validation["warnings"] = validation.get("warnings", []) + erc_warnings
    
    # summary 업데이트
    validation["summary"]["error_count"] = len(validation["errors"])
    validation["summary"]["warning_count"] = len(validation["warnings"])
    validation["summary"]["overall_status"] = determine_overall_status(
        validation["errors"], 
        validation["warnings"]
    )
    validation["summary"]["kicad_erc_integrated"] = True
    
    return validation


def convert_erc_violation(violation: Dict, sheet_path: str) -> Dict[str, Any]:
    """
    KiCad ERC violation을 우리 형식으로 변환
    """
    severity = violation.get("severity", "warning")
    v_type = violation.get("type", "unknown")
    description = violation.get("description", "")
    
    # items에서 위치 정보 추출
    items = violation.get("items", [])
    location = sheet_path
    component = ""
    
    if items:
        first_item = items[0]
        component = first_item.get("description", "")
        location = f"{sheet_path} - {component}"
    
    # 타입별 제목 및 제안사항 매핑
    type_info = get_erc_type_info(v_type)
    
    return {
        "type": f"kicad_erc_{v_type}",
        "severity": "error" if severity == "error" else "warning",
        "title": type_info["title"],
        "message": description,
        "suggestion": type_info["suggestion"],
        "location": location,
        "component": component,
        "source": "kicad_erc"
    }


def get_erc_type_info(erc_type: str) -> Dict[str, str]:
    """
    ERC 타입별 제목과 제안사항 반환
    """
    type_map = {
        "footprint_link_issues": {
            "title": "풋프린트 연결 문제",
            "suggestion": "풋프린트 라이브러리를 확인하고 올바른 경로로 설정하세요"
        },
        "lib_symbol_mismatch": {
            "title": "라이브러리 심볼 불일치",
            "suggestion": "심볼을 라이브러리에서 다시 동기화하세요"
        },
        "same_local_global_label": {
            "title": "로컬/글로벌 레이블 이름 중복",
            "suggestion": "레이블 이름을 구분하거나 의도한 것인지 확인하세요"
        },
        "unconnected_pin": {
            "title": "연결되지 않은 핀",
            "suggestion": "핀을 네트에 연결하거나 'no connect' 플래그를 추가하세요"
        },
        "power_pin_not_driven": {
            "title": "전원 핀 미구동",
            "suggestion": "전원 핀에 전원을 공급하거나 PWR_FLAG를 추가하세요"
        },
        "duplicate_reference": {
            "title": "중복된 참조 지정자",
            "suggestion": "부품 참조 지정자를 고유하게 수정하세요"
        },
        "different_unit_footprint": {
            "title": "다른 유닛 풋프린트",
            "suggestion": "같은 부품의 모든 유닛이 동일한 풋프린트를 사용하는지 확인하세요"
        },
        "missing_power_input_pin": {
            "title": "전원 입력 핀 누락",
            "suggestion": "VCC/GND 핀이 제대로 연결되었는지 확인하세요"
        },
        "pin_not_connected": {
            "title": "핀 미연결",
            "suggestion": "핀을 연결하거나 의도적 미연결이면 no-connect 심볼을 추가하세요"
        },
        "pin_not_driven": {
            "title": "핀 미구동",
            "suggestion": "입력 핀에 신호 소스를 연결하세요"
        }
    }
    
    return type_map.get(erc_type, {
        "title": f"ERC 규칙 위반 ({erc_type})",
        "suggestion": "KiCad에서 해당 규칙을 확인하세요"
    })


def determine_overall_status(errors: list, warnings: list) -> str:
    """전체 상태 판단"""
    if len(errors) > 0:
        return "error"
    elif len(warnings) > 3:
        return "warning"
    elif len(warnings) > 0:
        return "caution"
    else:
        return "good"


def generate_bom(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    BOM (Bill of Materials) 생성
    
    Args:
        parsed_data: 파싱된 회로 데이터
    
    Returns:
        {
            "items": [...],
            "total_unique": int,
            "total_quantity": int
        }
    """
    parts = parsed_data.get("parts", [])
    
    # 부품을 타입-값별로 그룹화
    bom_dict = {}
    
    for part in parts:
        # 전원 심볼, 가상 심볼 제외
        part_type = part.get("type", "unknown")
        ref = part.get("reference", "") or part.get("name", "")
        
        # 제외 조건: power_symbol, power, gnd, flag 타입 또는 '#'로 시작하는 레퍼런스
        if part_type in ["power_symbol", "power", "gnd", "flag"] or (ref and ref.startswith("#")):
            continue
        
        # KiCad와 EAGLE 호환
        part_type_display = part.get("deviceset") or part.get("value") or "Unknown"
        value = part.get("value", "")
        package = part.get("device") or part.get("footprint") or ""
        name = part.get("name") or part.get("reference") or ""
        
        # 키 생성 (타입-값-패키지)
        key = f"{part_type_display}_{value}_{package}".strip('_')
        
        if key not in bom_dict:
            bom_dict[key] = {
                "designator_prefix": name[0] if name else "?",
                "type": part_type_display,
                "value": value if value else "N/A",
                "package": package if package else "N/A",
                "designators": [],
                "quantity": 0
            }
        
        bom_dict[key]["designators"].append(name)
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
        analysis_result: analyze_circuit_file의 반환값 또는 CircuitValidator.validate() 결과
    
    Returns:
        AI에게 전달할 포맷된 문자열
    """
    if not analysis_result.get("success"):
        return f"파일 분석 실패: {analysis_result.get('error', 'Unknown error')}"
    
    # 새로운 CircuitValidator 형식 지원
    if "summary" in analysis_result:
        summary = analysis_result.get("summary", {})
        validation = analysis_result.get("validation", {})
        
        output = []
        output.append("=== 회로 파일 자동 분석 결과 ===\n")
        
        # 기본 정보
        file_info = analysis_result.get("file_info", {})
        output.append(f"파일명: {file_info.get('filename', 'unknown')}")
        output.append(f"파일 타입: {summary.get('file_type', 'unknown')}")
        
        # validation에서 실제 에러/경고 추출
        val_errors = validation.get("errors", [])
        val_warnings = validation.get("warnings", [])
        logical_errors = validation.get("logical_errors", {})
        structural_errors = validation.get("structural_errors", {})
        
        output.append(f"심각도: {'🔴 심각' if val_errors else '🟡 경고' if val_warnings else '🟢 정상'}\n")
        
        # 통계 요약
        output.append(f"--- 문제 요약 ---")
        output.append(f"Errors: {len(val_errors)}개")
        output.append(f"Warnings: {len(val_warnings)}개")
        
        # 논리적/구조적 오류 개수 계산
        logical_count = sum(len(items) for items in logical_errors.values() if isinstance(items, list))
        structural_count = sum(len(items) for items in structural_errors.values() if isinstance(items, list))
        output.append(f"논리적 오류: {logical_count}개")
        output.append(f"구조적 오류: {structural_count}개")
        output.append(f"총 문제: {len(val_errors) + len(val_warnings)}개\n")
        
        # 논리적 오류 상세 (KiCad ERC)
        if logical_errors:
            output.append(f"--- 🔴 논리적 오류 (KiCad ERC 검증) ---")
            for category, items in logical_errors.items():
                if items and isinstance(items, list):
                    for item in items[:3]:  # 각 카테고리당 최대 3개
                        if isinstance(item, dict):
                            output.append(f"• [{category}] {item.get('title', item.get('message', 'N/A'))}")
                            if item.get('location'):
                                output.append(f"  위치: {item.get('location')}")
                            if item.get('message'):
                                output.append(f"  문제: {item.get('message')}")
                            if item.get('suggestion'):
                                output.append(f"  해결: {item.get('suggestion')}")
                            output.append("")
            output.append("")
        
        # 구조적 오류 상세 (IPC 표준)
        if structural_errors:
            output.append(f"--- 🟡 구조적 오류 (IPC 표준 기반) ---")
            for category, items in structural_errors.items():
                if items and isinstance(items, list):
                    for item in items[:3]:  # 각 카테고리당 최대 3개
                        if isinstance(item, dict):
                            output.append(f"• [{category}] {item.get('title', item.get('message', 'N/A'))}")
                            if item.get('location'):
                                output.append(f"  위치: {item.get('location')}")
                            if item.get('message'):
                                output.append(f"  문제: {item.get('message')}")
                            if item.get('suggestion'):
                                output.append(f"  해결: {item.get('suggestion')}")
                            output.append("")
            output.append("")
        
        # Errors (통합된 에러 목록, 최대 5개)
        if val_errors:
            output.append(f"--- 🚨 통합 오류 목록 ---")
            for i, error in enumerate(val_errors[:5], 1):
                output.append(f"{i}. [{error.get('severity', 'error')}] {error.get('title', '')}")
                output.append(f"   위치: {error.get('location', 'N/A')}")
                output.append(f"   문제: {error.get('message', '')}")
                if error.get('suggestion'):
                    output.append(f"   해결: {error.get('suggestion', '')}")
                output.append("")
            if len(val_errors) > 5:
                output.append(f"... 외 {len(val_errors) - 5}개 오류\n")
        
        # Warnings (최대 5개)
        if val_warnings:
            output.append(f"--- ⚠️ 주요 경고 ---")
            for i, warning in enumerate(val_warnings[:5], 1):
                output.append(f"{i}. [{warning.get('severity', 'warning')}] {warning.get('title', '')}")
                output.append(f"   위치: {warning.get('location', 'N/A')}")
                output.append(f"   문제: {warning.get('message', '')}")
                if warning.get('suggestion'):
                    output.append(f"   해결: {warning.get('suggestion', '')}")
                output.append("")
            if len(val_warnings) > 5:
                output.append(f"... 외 {len(val_warnings) - 5}개 경고\n")
        
        # BOM 정보
        bom = analysis_result.get("bom", {})
        if bom and bom.get("items"):
            output.append(f"--- 📋 BOM (부품 목록) ---")
            output.append(f"총 부품 종류: {bom.get('total_unique', 0)}개")
            output.append(f"총 부품 수량: {bom.get('total_quantity', 0)}개")
            items = bom.get("items", [])[:5]
            if items:
                output.append("\n주요 부품:")
                for item in items:
                    output.append(f"  - {item.get('designators', 'N/A')}: {item.get('value', 'N/A')} ({item.get('package', 'N/A')}) x{item.get('quantity', 1)}")
            output.append("")
        
        # 종합 평가
        output.append(f"--- 종합 평가 ---")
        if val_errors:
            output.append(f"🚨 {len(val_errors)}개의 오류가 발견되었습니다. 수정이 필요합니다.")
        elif val_warnings:
            output.append(f"⚠️ {len(val_warnings)}개의 경고가 있습니다. 검토를 권장합니다.")
        else:
            output.append(f"✅ 회로 설계가 우수합니다!")
        
        return "\n".join(output)
    
    # 기존 형식 지원 (하위호환성)
    parsed = analysis_result.get("parsed_data", {})
    validation = analysis_result.get("validation", {})
    summary = analysis_result.get("summary", {})
    
    # 포맷팅
    output = []
    output.append("=== 회로 파일 자동 분석 결과 ===\n")
    
    # 1. 기본 정보
    output.append(f"파일 타입: {summary.get('file_type', 'unknown')}")
    output.append(f"포맷: {summary.get('format', 'unknown')}")
    output.append(f"전체 상태: {summary.get('status', 'unknown')}")
    output.append(f"부품 개수: {summary.get('total_components', 0)}개\n")
    
    # KiCad ERC 통합 여부
    if validation.get("summary", {}).get("kicad_erc_integrated"):
        output.append("✅ KiCad 공식 ERC 검사 결과 포함\n")
    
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
        for i, error in enumerate(errors[:10], 1):  # 최대 10개
            source = " [KiCad ERC]" if error.get("source") == "kicad_erc" else ""
            output.append(f"{i}. [{error.get('location', 'N/A')}] {error.get('title', '')}{source}")
            output.append(f"   문제: {error.get('message', '')}")
            output.append(f"   해결: {error.get('suggestion', '')}")
        if len(errors) > 10:
            output.append(f"   ... 외 {len(errors) - 10}개 오류")
        output.append("")
    
    # 4. 경고
    warnings = validation.get("warnings", [])
    if warnings:
        output.append(f"--- ⚠️ 경고 ({len(warnings)}개) ---")
        for i, warning in enumerate(warnings[:10], 1):  # 최대 10개
            source = " [KiCad ERC]" if warning.get("source") == "kicad_erc" else ""
            output.append(f"{i}. [{warning.get('location', 'N/A')}] {warning.get('title', '')}{source}")
            output.append(f"   {warning.get('message', '')}")
        if len(warnings) > 10:
            output.append(f"   ... 외 {len(warnings) - 10}개 경고")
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
            output.append("⚠️ 일부 개선 사항이 있습니다.")
    else:
        output.append("🚨 심각한 문제가 발견되었습니다. 수정이 필요합니다.")
    
    return "\n".join(output)