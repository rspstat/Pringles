# Use the full analyzer to produce BOM, graph analysis and quality score
from .kicad_parser import KicadParser
from .circuit_validator import CircuitValidator
from .circuit_analyzer import analyze_circuit_file
from typing import Dict, List, Any, Tuple

# 📌 Room별 업로드된 파일 추적 (메모리 저장소 - 프로덕션에서는 DB 사용 권장)
uploaded_files_registry = {}  # {room_id: {filename: content, ...}}


def register_uploaded_file(room_id: str, filename: str, content: str):
    """
    Room별로 업로드된 파일을 저장소에 등록
    계층 구조 파일이 모두 도착했을 때 병합 분석 수행
    """
    if room_id not in uploaded_files_registry:
        uploaded_files_registry[room_id] = {}
    
    uploaded_files_registry[room_id][filename] = content
    print(f"[DEBUG] File registered - room: {room_id}, file: {filename}")
    print(f"[DEBUG] Current files in room: {list(uploaded_files_registry[room_id].keys())}")


def get_registered_files(room_id: str) -> Dict[str, str]:
    """
    특정 Room에 등록된 모든 파일 반환
    """
    return uploaded_files_registry.get(room_id, {})


def check_hierarchical_completeness(room_id: str, required_sheets: List[str]) -> Dict[str, Any]:
    """
    필요한 계층 구조 파일이 모두 도착했는지 확인
    required_sheets: ["pic_programmer.kicad_sch", "pic_sockets.kicad_sch"] 형식
    
    Returns:
        {
            "complete": bool,
            "missing_files": [list of missing filenames],
            "available_files": [list of available filenames],
            "ready_for_merge": bool
        }
    """
    registered = get_registered_files(room_id)

    # 소문자 기준으로 매칭해 파일명 대소문자/경로 차이를 흡수
    available_files = list(registered.keys())
    available_lc = {f.lower(): f for f in available_files}
    missing_files = []
    for req in required_sheets:
        if req.lower() not in available_lc:
            missing_files.append(req)
    
    return {
        "complete": len(missing_files) == 0,
        "missing_files": missing_files,
        "available_files": available_files,
        "required_files": required_sheets,
        "ready_for_merge": len(missing_files) == 0 and len(available_files) > 1
    }


async def merge_hierarchical_files(room_id: str, main_sch_content: str, required_sheets: List[str]):
    """
    계층 구조 파일들을 모두 수집해서 **실제 병합 검증** 수행
    - required_sheets: ["pic_programmer.kicad_sch", "pic_sockets.kicad_sch"]
    - 등록된 모든 시트(.kicad_sch)를 파싱 후 파츠/넷/라벨을 합쳐 단일 검증 수행
    """
    from app.services.kicad_parser import parse_kicad_file
    from app.services.circuit_validator import CircuitValidator
    from app.services.circuit_analyzer import generate_bom
    from app.services.design_quality_scorer import DesignQualityScorer
    from app.services.circuit_graph_analyzer import analyze_circuit_graph

    print(f"[DEBUG] Starting hierarchical merge - room: {room_id}, sheets: {required_sheets}")

    registered = get_registered_files(room_id)

    # 1) 수집 대상: root + 필요한 시트 + 추가 업로드된 .kicad_sch
    target_files: List[Tuple[str, str]] = []
    target_files.append(("root", main_sch_content))
    for sheet_filename in required_sheets:
        if sheet_filename in registered:
            target_files.append((sheet_filename, registered[sheet_filename]))
        else:
            print(f"[WARN] Missing sheet file during merge: {sheet_filename}")
    for fname, content in registered.items():
        if fname.endswith(".kicad_sch") and fname not in [t[0] for t in target_files]:
            target_files.append((fname, content))

    # 2) 파싱 후 병합
    merged = {
        "file_type": "schematic",
        "format": "kicad",
        "parts": [],
        "nets": [],
        "wires": [],
        "labels": [],
        "power_nets": [],
        "statistics": {}
    }

    for fname, content in target_files:
        try:
            parsed = parse_kicad_file(content, ".kicad_sch")
            merged["parts"].extend(parsed.get("parts", []))
            merged["nets"].extend(parsed.get("nets", []))
            merged["wires"].extend(parsed.get("wires", []))
            merged["labels"].extend(parsed.get("labels", []))
            merged["power_nets"].extend(parsed.get("power_nets", []))
        except Exception as e:
            print(f"[WARN] Failed to parse {fname}: {e}")

    # 중복 부품 제거 (이름 기준)
    seen_parts = set()
    unique_parts = []
    real_parts = []  # 실제 부품만 (전원 심볼 제외)
    type_counts = {}
    for p in merged["parts"]:
        name = p.get("name")
        if name and name not in seen_parts:
            seen_parts.add(name)
            unique_parts.append(p)
            p_type = p.get("type", "unknown")
            # 전원 심볼 제외 및 가상 심볼 필터링
            if p_type not in ["power_symbol", "power", "gnd", "flag"]:
                # Reference Designator가 '#'으로 시작하는 심볼도 제외
                ref = p.get("reference", "")
                if not (ref and ref.startswith("#")):
                    real_parts.append(p)
                    type_counts[p_type] = type_counts.get(p_type, 0) + 1
    merged["parts"] = unique_parts

    merged["statistics"] = {
        "part_count": len(real_parts),  # 실제 부품만 카운트
        "total_parts": len(real_parts),  # 실제 부품만 카운트
        "total_symbols": len(unique_parts),  # 전체 심볼 (전원 포함)
        "net_count": len(merged["nets"]),
        "wire_count": len(merged["wires"]),
        "label_count": len(merged["labels"]),
        "component_types": type_counts,
    }

    # 3) 검증
    validation = CircuitValidator.validate(merged)

    # 4) BOM 생성
    bom = generate_bom(merged)

    # 5) 그래프 분석 (계층 병합된 회로도도 위치/연결 포함)
    graph_analysis = analyze_circuit_graph(
        merged,
        validation_data=validation.get("validation", validation)
    )

    # 5) 품질 점수 산출
    analysis_stub = {
        "success": True,
        "file_info": {"filename": "hierarchical_merge", "extension": ".kicad_sch"},
        "parsed_data": merged,
        "validation": validation,
        "bom": bom
    }
    quality = DesignQualityScorer.calculate_quality_score(analysis_stub)

    # 6) 요약
    logical_errors = validation.get("logical_errors", {})
    structural_errors = validation.get("structural_errors", {})
    error_count = sum(len(v) for v in logical_errors.values())
    structural_error_count = sum(len(v) for v in structural_errors.values())

    summary = {
        "part_count": merged["statistics"]["part_count"],
        "total_components": merged["statistics"]["part_count"],
        "error_count": error_count,
        "structural_error_count": structural_error_count,
        "warning_count": 0,
        "critical_count": 0
    }

    result = {
        "success": True,
        "file_info": {"filename": "hierarchical_merge", "extension": ".kicad_sch"},
        "parsed_data": merged,
        "validation": validation,
        "bom": bom,
        "quality_score": quality,
        "statistics": merged.get("statistics", {}),
        "graph_analysis": graph_analysis,
        "summary": summary,
        "hierarchical_info": {
            "merged": True,
            "sheets": [t[0] for t in target_files],
            "note": "Merged root + sub-sheets for validation"
        }
    }

    return result


async def process_circuit_files(sch_content: str = None, pcb_content: str = None):
    """
    회로도(SCH)와 PCB 파일 내용을 받아 파싱하고, 데이터를 병합한 뒤 검증을 수행함
    """
    
    print(f"[DEBUG] process_circuit_files called - sch_content: {len(sch_content) if sch_content else 0} chars, pcb_content: {len(pcb_content) if pcb_content else 0} chars")
    
    # 1. SCH + PCB 모두 있으면 병합 분석
    if sch_content and pcb_content:
        print(f"[DEBUG] Both SCH and PCB provided - merging and analyzing")
        try:
            # SCH와 PCB를 각각 분석
            sch_result = analyze_circuit_file(sch_content, '.kicad_sch', 'uploaded.sch')
            pcb_result = analyze_circuit_file(pcb_content, '.kicad_pcb', 'uploaded.pcb')
            
            # 병합: SCH 기반 + PCB 정보 추가
            if sch_result.get("success") and pcb_result.get("success"):
                merged_data = _merge_sch_and_pcb(sch_result, pcb_result)
                print(f"[DEBUG] Merged result keys: {list(merged_data.keys())}")
                return merged_data
            else:
                # 둘 중 하나라도 실패하면 SCH 우선
                return sch_result if sch_result.get("success") else pcb_result
        except Exception as e:
            print(f"Merge failed: {e}")
            import traceback
            traceback.print_exc()
            # 병합 실패 시 SCH 분석 반환
            return analyze_circuit_file(sch_content, '.kicad_sch', 'uploaded.sch')
    
    # 2. SCH만 있으면 SCH 분석
    elif sch_content:
        print(f"[DEBUG] Only SCH provided - analyzing schematic")
        try:
            result = analyze_circuit_file(sch_content, '.kicad_sch', 'uploaded.sch')
            print(f"[DEBUG] analyze_circuit_file result keys: {list(result.keys())}")
            return result
        except Exception as e:
            print(f"analyze_circuit_file failed: {e}")
            return {"success": False, "error": str(e)}

    # 3. PCB만 있으면 PCB 분석
    elif pcb_content:
        print(f"[DEBUG] Only PCB provided - analyzing PCB")
        try:
            result = analyze_circuit_file(pcb_content, '.kicad_pcb', 'uploaded.pcb')
            print(f"[DEBUG] analyze_circuit_file (pcb) result keys: {list(result.keys())}")
            return result
        except Exception as e:
            print(f"analyze_circuit_file (pcb) failed: {e}")
            return {"success": False, "error": str(e)}

    print("[DEBUG] No valid data to analyze")
    return {"success": False, "error": "No valid data to analyze"}

def _merge_sch_and_pcb(sch_result, pcb_result):
    """
    SCH 분석 결과와 PCB 분석 결과를 병합
    - SCH: 부품, 회로도 연결, 논리적 오류
    - PCB: 풋프린트, 트랙, 비아, 구조적 오류
    """
    merged = sch_result.copy()
    
    # parsed_data 병합
    merged_parsed_data = sch_result.get("parsed_data", {}).copy()
    pcb_parsed_data = pcb_result.get("parsed_data", {})
    
    # PCB 정보 추가
    merged_parsed_data["pcb_footprints"] = pcb_parsed_data.get("footprints", [])
    merged_parsed_data["pcb_nets"] = pcb_parsed_data.get("nets", [])
    merged_parsed_data["pcb_tracks"] = pcb_parsed_data.get("tracks", [])
    merged_parsed_data["pcb_vias"] = pcb_parsed_data.get("vias", [])
    merged_parsed_data["file_type"] = "merged"
    
    merged["parsed_data"] = merged_parsed_data
    
    # 통계 병합 (parsed_data에서 추출)
    merged_stats = sch_result.get("parsed_data", {}).get("statistics", {}).copy()
    pcb_stats = pcb_result.get("parsed_data", {}).get("statistics", {})
    
    # PCB 통계 추가
    merged_stats["pcb_elements"] = pcb_stats.get("total_elements", 0)
    merged_stats["pcb_nets"] = pcb_stats.get("total_nets", 0)
    merged_stats["pcb_tracks"] = pcb_stats.get("total_tracks", 0)
    merged_stats["pcb_vias"] = pcb_stats.get("total_vias", 0)
    merged_stats["total_track_length_mm"] = pcb_stats.get("total_track_length_mm", 0)
    
    # 최상위 레벨과 parsed_data에 모두 추가
    merged["statistics"] = merged_stats
    merged["parsed_data"]["statistics"] = merged_stats
    
    # BOM은 SCH에서 가져오기 (PCB는 BOM 정보가 없음)
    merged["bom"] = sch_result.get("bom", {})
    
    # 그래프 분석: SCH 기반 (네트 정보) + PCB 레이아웃 정보 추가 가능
    merged["graph_analysis"] = sch_result.get("graph_analysis", {})
    
    # 검증 결과 병합
    merged_validation = sch_result.get("validation", {}).copy()
    pcb_validation = pcb_result.get("validation", {})
    
    # 구조적 오류 병합 (카테고리별로 보존)
    merged_struct_errors = sch_result.get("validation", {}).get("structural_errors", {}).copy()
    pcb_struct_errors = pcb_validation.get("structural_errors", {})
    
    # PCB 구조적 오류 추가 (SCH 것은 보존)
    for category, issues in pcb_struct_errors.items():
        if category not in merged_struct_errors:
            merged_struct_errors[category] = issues
        else:
            # 같은 카테고리가 있으면 리스트 확장
            if isinstance(merged_struct_errors[category], list) and isinstance(issues, list):
                merged_struct_errors[category].extend(issues)
    
    merged_validation["structural_errors"] = merged_struct_errors
    
    merged["validation"] = merged_validation
    
    # 요약 정보 업데이트
    merged_summary = sch_result.get("summary", {}).copy()
    
    # 에러 수 합산
    merged_summary["error_count"] = (
        sch_result.get("summary", {}).get("error_count", 0) + 
        pcb_result.get("summary", {}).get("error_count", 0)
    )
    merged_summary["warning_count"] = (
        sch_result.get("summary", {}).get("warning_count", 0) + 
        pcb_result.get("summary", {}).get("warning_count", 0)
    )
    
    merged["summary"] = merged_summary
    
    return merged