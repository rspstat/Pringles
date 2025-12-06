"""
회로 검증기 - KiCad ERC 기반 객관적 검증
논리적 오류: KiCad ERC 결과 (객관적)
구조적 오류: IPC 표준 + 설계 규칙 (업계 표준)
"""
from typing import Dict, List, Any, Tuple
import os
from .advanced_validator import AdvancedValidator

# Helper function for coordinate proximity check
def _is_nearby(coord1: Tuple[float, float], coord2: Tuple[float, float], threshold: float = 15.0) -> bool:
    """두 좌표가 충분히 가까운지 확인 (와이어 연결점 허용 오차, 기본값 15픽셀)"""
    x1, y1 = coord1
    x2, y2 = coord2
    distance = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    return distance <= threshold


class CircuitValidator:
    """회로 검증 - ERC 기반 객관적 검증"""
    
    # 심각도 레벨
    SEVERITY_CRITICAL = "critical"
    SEVERITY_ERROR = "error"
    SEVERITY_WARNING = "warning"
    SEVERITY_INFO = "info"
    
    # 검증 출처
    SOURCE_KICAD_ERC = "KiCad ERC"
    SOURCE_IPC_STANDARD = "IPC Standard"
    SOURCE_HEURISTIC = "Design Heuristic"
    
    @staticmethod
    def validate(parsed_data: Dict[str, Any], file_path: str = None) -> Dict[str, Any]:
        """
        회로 데이터 검증 - ERC 기반
        
        Args:
            parsed_data: 파싱된 회로 데이터
            file_path: 원본 파일 경로 (ERC 실행용)
        
        Returns:
            {
                "logical_errors": {
                    "power_issues": [],      # KiCad ERC 검증
                    "connectivity": [],      # KiCad ERC 검증
                    "signal_flow": [],       # KiCad ERC 검증
                    "pin_consistency": []    # KiCad ERC 검증
                },
                "structural_errors": {
                    "component_selection": [],  # IPC + 설계 규칙
                    "net_naming": [],          # 설계 규칙
                    "footprint": [],           # IPC 표준
                    "design_rules": []         # IPC 표준
                },
                "summary": {...}
            }
        """
        logical_errors = {
            "power_issues": [],
            "connectivity": [],
            "signal_flow": [],
            "pin_consistency": []
        }
        
        structural_errors = {
            "component_selection": [],
            "net_naming": [],
            "footprint": [],
            "design_rules": []
        }
        
        file_type = parsed_data.get("file_type")
        
        # ==================== 논리적 오류: KiCad ERC 기반 + Fallback ====================
        # 1. ERC 실행 시도 (file_path가 있고 파일이 존재하는 경우)
        erc_successful = False
        if file_path and file_type == "schematic":
            try:
                erc_errors = CircuitValidator._validate_with_erc(file_path, parsed_data)
                if erc_errors and any([erc_errors.get(k) for k in ["power_issues", "connectivity", "signal_flow", "pin_consistency"]]):
                    logical_errors["power_issues"] = erc_errors["power_issues"]
                    logical_errors["connectivity"] = erc_errors["connectivity"]
                    logical_errors["signal_flow"] = erc_errors["signal_flow"]
                    logical_errors["pin_consistency"] = erc_errors["pin_consistency"]
                    erc_successful = True
                    print(f"[DEBUG validate] ERC completed successfully")
            except Exception as e:
                print(f"[DEBUG validate] ERC failed: {e}")
        
        # 2. ERC 실패 또는 실행 불가 → Fallback: 기본 논리 검증 항상 실행
        if not erc_successful:
            print(f"[DEBUG validate] Using fallback logical check (ERC not available)")
            fallback = CircuitValidator._basic_logical_check(parsed_data)
            logical_errors["power_issues"] = fallback["power_issues"]
            logical_errors["connectivity"] = fallback["connectivity"]
            logical_errors["signal_flow"] = fallback["signal_flow"]  # 🆕 출력 충돌 추가
        
        # ================================================================
        # [신규 추가] 고급 논리/정량 검증 (Advanced Check) 실행 및 통합
        # ================================================================
        advanced_issues = AdvancedValidator.validate(parsed_data)
        
        # 결과를 적절한 카테고리(예: logical_errors)에 통합
        # 여기서는 'advanced_logic'이라는 새로운 키를 만들거나 기존 키에 매핑
        if "advanced_logic" not in logical_errors:
            logical_errors["advanced_logic"] = []
            
        for issue in advanced_issues:
            # 포맷 통일 (필요시)
            formatted_issue = {
                "type": "advanced_rule",
                "category": "logical",
                "subcategory": "advanced",
                "severity": issue.get("severity", "warning"),
                "title": issue.get("title"),
                "message": issue.get("message"),
                "description": issue.get("message"),
                "suggestion": issue.get("suggestion"),
                "location": "Schematic",
                "impact": "기능 오류 또는 부품 손상",
                "source": "Advanced Logic Check",
                "validation_level": "heuristic",
                "confidence": "medium"
            }
            logical_errors["advanced_logic"].append(formatted_issue)
        # ================================================================

        # ==================== 구조적 오류: IPC 표준 + 설계 규칙 ====================
        if file_type == "schematic":
            structural_errors["component_selection"] = CircuitValidator._check_component_selection(parsed_data)
            structural_errors["net_naming"] = CircuitValidator._check_net_naming(parsed_data)
            structural_errors["footprint"] = CircuitValidator._check_footprint(parsed_data)
            structural_errors["design_rules"] = CircuitValidator._check_design_rules(parsed_data)
        
        elif file_type == "pcb":
            logical_errors["connectivity"] = CircuitValidator._check_pcb_connectivity(parsed_data)
            structural_errors["design_rules"] = CircuitValidator._check_pcb_design_rules(parsed_data)
        
        # 통계 계산
        summary = CircuitValidator._calculate_summary(logical_errors, structural_errors)
        
        # 🔍 디버그: 구조적 오류 개수 확인
        structural_error_count = sum(len(issues) for issues in structural_errors.values() if isinstance(issues, list))
        print(f"[DEBUG validate] Structural errors count: {structural_error_count}")
        print(f"[DEBUG validate] Structural errors keys: {list(structural_errors.keys())}")
        for key, issues in structural_errors.items():
            if isinstance(issues, list):
                print(f"[DEBUG validate]   {key}: {len(issues)} issues")
        
        # 🆕 호환성: 기존 형식도 함께 반환 (errors, warnings 배열)
        all_errors = []
        all_warnings = []
        all_info = []
        
        # logical_errors에서 수집
        for category_issues in logical_errors.values():
            for issue in category_issues:
                if issue.get("severity") in [CircuitValidator.SEVERITY_CRITICAL, CircuitValidator.SEVERITY_ERROR]:
                    all_errors.append(issue)
                elif issue.get("severity") == CircuitValidator.SEVERITY_WARNING:
                    all_warnings.append(issue)
                else:
                    all_info.append(issue)
        
        # structural_errors에서 수집
        for category_issues in structural_errors.values():
            for issue in category_issues:
                if issue.get("severity") == CircuitValidator.SEVERITY_ERROR:
                    all_errors.append(issue)
                elif issue.get("severity") == CircuitValidator.SEVERITY_WARNING:
                    all_warnings.append(issue)
                else:
                    all_info.append(issue)
        
        return {
            # 🆕 새 구조 (논리적/구조적 분리)
            "logical_errors": logical_errors,
            "structural_errors": structural_errors,
            
            # 🆕 기존 구조 (호환성)
            "errors": all_errors,
            "warnings": all_warnings,
            "info": all_info,
            
            "summary": summary,
            "validation_info": {
                "logical_validation": "KiCad ERC" if file_path else "Heuristic",
                "structural_validation": "IPC Standard + Design Rules",
                "erc_available": file_path is not None
            }
        }
    
    # ==================== KiCad ERC 기반 검증 ====================
    
    @staticmethod
    def _validate_with_erc(file_path: str, parsed_data: Dict) -> Dict[str, List[Dict]]:
        """KiCad ERC 실행 및 결과 파싱 - 객관적 검증"""
        from .kicad_erc_service import KicadERCService
        
        erc_result = {
            "power_issues": [],
            "connectivity": [],
            "signal_flow": [],
            "pin_consistency": []
        }
        
        try:
            # KiCad ERC 실행
            service = KicadERCService()
            erc_output = service.run_erc(file_path)
            
            if not erc_output.get("success"):
                # ERC 실패 시 기본 분석으로 폴백
                return CircuitValidator._basic_logical_check(parsed_data)
            
            # ERC 결과 파싱
            erc_errors = erc_output.get("errors", [])
            erc_warnings = erc_output.get("warnings", [])
            
            # ERC 오류를 카테고리별로 분류
            for error in erc_errors:
                error_type = error.get("type", "").lower()
                message = error.get("message", "")
                
                # 전원 관련 오류
                if any(keyword in message.lower() for keyword in ["power", "vcc", "vdd", "gnd", "vss"]):
                    erc_result["power_issues"].append({
                        "type": error_type,
                        "category": "logical",
                        "subcategory": "power_issues",
                        "severity": CircuitValidator.SEVERITY_CRITICAL,
                        "title": error.get("severity", "Error") + ": " + error.get("type", "전원 오류"),
                        "message": message,
                        "description": f"KiCad ERC에서 감지한 전원 관련 오류입니다",
                        "suggestion": "KiCad ERC 결과를 확인하고 회로를 수정하세요",
                        "location": error.get("location", "Unknown"),
                        "impact": "회로 동작 불가",
                        "source": CircuitValidator.SOURCE_KICAD_ERC,
                        "validation_level": "erc_verified",
                        "confidence": "high"
                    })
                
                # 연결성 오류
                elif any(keyword in message.lower() for keyword in ["unconnected", "not connected", "no connection"]):
                    erc_result["connectivity"].append({
                        "type": error_type,
                        "category": "logical",
                        "subcategory": "connectivity",
                        "severity": CircuitValidator.SEVERITY_ERROR,
                        "title": error.get("severity", "Error") + ": " + error.get("type", "연결 오류"),
                        "message": message,
                        "description": f"KiCad ERC에서 감지한 연결성 오류입니다",
                        "suggestion": "부품 연결을 확인하세요",
                        "location": error.get("location", "Unknown"),
                        "impact": "회로 일부 동작 불가",
                        "source": CircuitValidator.SOURCE_KICAD_ERC,
                        "validation_level": "erc_verified",
                        "confidence": "high"
                    })
                
                # 핀 연결 오류
                elif any(keyword in message.lower() for keyword in ["pin", "input", "output"]):
                    erc_result["signal_flow"].append({
                        "type": error_type,
                        "category": "logical",
                        "subcategory": "signal_flow",
                        "severity": CircuitValidator.SEVERITY_ERROR,
                        "title": error.get("severity", "Error") + ": " + error.get("type", "핀 연결 오류"),
                        "message": message,
                        "description": f"KiCad ERC에서 감지한 핀 연결 오류입니다",
                        "suggestion": "핀 타입과 연결을 확인하세요",
                        "location": error.get("location", "Unknown"),
                        "impact": "신호 전달 오류",
                        "source": CircuitValidator.SOURCE_KICAD_ERC,
                        "validation_level": "erc_verified",
                        "confidence": "high"
                    })
            
            # ERC 경고도 처리
            for warning in erc_warnings:
                warning_type = warning.get("type", "").lower()
                message = warning.get("message", "")
                
                if any(keyword in message.lower() for keyword in ["duplicate", "conflict"]):
                    erc_result["signal_flow"].append({
                        "type": warning_type,
                        "category": "logical",
                        "subcategory": "signal_flow",
                        "severity": CircuitValidator.SEVERITY_WARNING,
                        "title": "Warning: " + warning.get("type", "신호 충돌"),
                        "message": message,
                        "description": f"KiCad ERC에서 감지한 경고입니다",
                        "suggestion": "신호 충돌을 확인하세요",
                        "location": warning.get("location", "Unknown"),
                        "impact": "잠재적 오류",
                        "source": CircuitValidator.SOURCE_KICAD_ERC,
                        "validation_level": "erc_verified",
                        "confidence": "medium"
                    })
            
            return erc_result
            
        except Exception as e:
            print(f"ERC 실행 실패: {e}")
            # ERC 실패 시 기본 분석으로 폴백
            return CircuitValidator._basic_logical_check(parsed_data)
    
    @staticmethod
    def _basic_logical_check(data: Dict) -> Dict[str, List[Dict]]:
        """기본 논리적 검증 (ERC 없을 때 폴백)"""
        result = {
            "power_issues": [],
            "connectivity": [],
            "signal_flow": [],
            "pin_consistency": []
        }
        
        parts = data.get("parts", [])
        nets = data.get("nets", [])
        power_nets = data.get("power_nets", [])
        wires = data.get("wires", [])
        labels = data.get("labels", [])
        
        # 🔍 디버그: 데이터 확인
        print(f"[DEBUG _basic_logical_check] parts: {len(parts)}, nets: {len(nets)}, wires: {len(wires)}, labels: {len(labels)}, power_nets: {len(power_nets)}")
        
        # Active component 확인 (전원 필요한 부품)
        has_active_components = any(
            part.get("type") in ["ic", "transistor", "led"] 
            for part in parts
        )
        
        # 1. 전원 네트 확인 (Active component가 있으면 필수)
        has_vcc = any('VCC' in net.upper() or 'VDD' in net.upper() for net in power_nets)
        has_gnd = any('GND' in net.upper() or 'VSS' in net.upper() for net in power_nets)
        
        if not has_vcc and has_active_components:
            result["power_issues"].append({
                "type": "power_missing",
                "category": "logical",
                "subcategory": "power_issues",
                "severity": CircuitValidator.SEVERITY_CRITICAL,
                "title": "전원 네트 누락",
                "message": "회로에 전원 네트(VCC/VDD)가 발견되지 않았습니다",
                "description": "IC 및 능동 소자가 동작하려면 전원 공급이 필수입니다",
                "suggestion": "VCC 또는 VDD 네트를 추가하고 모든 IC의 전원 핀에 연결하세요",
                "location": "전체 회로",
                "impact": "회로가 전혀 동작하지 않습니다",
                "source": CircuitValidator.SOURCE_HEURISTIC,
                "validation_level": "heuristic",
                "confidence": "medium",
                "note": "KiCad ERC로 검증 권장"
            })
        
        if not has_gnd and has_active_components:
            result["power_issues"].append({
                "type": "ground_missing",
                "category": "logical",
                "subcategory": "power_issues",
                "severity": CircuitValidator.SEVERITY_CRITICAL,
                "title": "그라운드 네트 누락",
                "message": "회로에 그라운드 네트(GND)가 발견되지 않았습니다",
                "description": "모든 회로는 기준 전위(GND)가 필요합니다",
                "suggestion": "GND 네트를 추가하고 모든 부품의 그라운드 핀에 연결하세요",
                "location": "전체 회로",
                "impact": "회로가 불안정하거나 동작하지 않습니다",
                "source": CircuitValidator.SOURCE_HEURISTIC,
                "validation_level": "heuristic",
                "confidence": "medium",
                "note": "KiCad ERC로 검증 권장"
            })
        
        # 🆕 2. 전원 쇼트 감지 (VCC-GND Short)
        # 방법 1: Net 기반 (명시적 net이 있는 경우)
        for net in nets:
            net_name = net.get("name", "").upper()
            connections = net.get("connections", [])
            
            # 같은 넷에 VCC와 GND가 동시에 연결되어 있는지 확인
            has_vcc = any(kw in net_name for kw in ["VCC", "VDD", "+5V", "+3V3", "+12V"])
            has_gnd = any(kw in net_name for kw in ["GND", "VSS", "AGND", "DGND"])
            
            if has_vcc and has_gnd:
                result["power_issues"].append({
                    "type": "power_short",
                    "category": "logical",
                    "subcategory": "power_issues",
                    "severity": CircuitValidator.SEVERITY_CRITICAL,
                    "title": "🔥 전원 단락 (VCC-GND Short)",
                    "message": f"전원과 그라운드가 직접 연결되었습니다: {net_name}",
                    "description": "VCC와 GND가 같은 넷에 연결되어 있으면 회로에 과전류가 흐릅니다",
                    "suggestion": "와이어를 제거하거나 회로 연결을 수정하세요",
                    "location": f"Net: {net_name}",
                    "impact": "🚨 회로 파손, 화재 위험",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "critical",
                    "confidence": "high"
                })
        
        # 방법 2: 좌표 기반 와이어 추적 (net 정보가 없을 때 폴백)
        if not nets and wires:
            print("[DEBUG] Net 정보 없음 - 좌표 기반 쇼트 감지 시도")
            vcc_gnd_short = CircuitValidator._detect_wire_short_by_coordinates(parts, wires, labels)
            if vcc_gnd_short:
                result["power_issues"].append(vcc_gnd_short)
        
        # 🆕 2-1. 좌표 기반 출력 충돌 감지 (net 정보가 없을 때 폴백)
        if not nets and wires:
            print("[DEBUG] Net 정보 없음 - 좌표 기반 출력 충돌 감지 시도")
            output_conflict = CircuitValidator._detect_output_conflict_by_coordinates(parts, wires)
            if output_conflict:
                result["signal_flow"].append(output_conflict)
        
        # 🆕 3. 출력 충돌 감지 (Output Conflict)
        # 각 넷에 연결된 핀의 타입을 확인
        for net in nets:
            net_name = net.get("name", "")
            connections = net.get("connections", [])
            
            # 출력 핀 개수 세기 (실제로는 부품 정보에서 핀 타입을 가져와야 하지만, 간략히 구현)
            output_parts = []
            for conn in connections:
                part_ref = conn.get("part", "")
                pin = conn.get("pin", "")
                # 간단한 휴리스틱: U로 시작하는 부품의 특정 핀을 출력으로 간주
                if part_ref and part_ref.startswith("U") and pin in ["2", "OUT", "Q"]:
                    output_parts.append(f"{part_ref}:{pin}")
            
            if len(output_parts) >= 2:
                result["signal_flow"].append({
                    "type": "output_conflict",
                    "category": "logical",
                    "subcategory": "signal_flow",
                    "severity": CircuitValidator.SEVERITY_CRITICAL,
                    "title": "⚡ 출력 충돌 (Output Conflict)",
                    "message": f"같은 넷에 여러 출력 핀이 연결됨: {', '.join(output_parts)}",
                    "description": "두 개 이상의 출력 핀이 같은 넷에 연결되면 신호 충돌이 발생합니다",
                    "suggestion": "출력 핀 중 하나를 제거하거나 버퍼를 추가하세요",
                    "location": f"Net: {net_name}",
                    "impact": "부품 손상, 오동작",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "critical",
                    "confidence": "medium"
                })
        
        # 2. 연결되지 않은 부품 (nets + wires + labels 모두 확인)
        connected_parts = set()
        
        # 방식 1: nets에서 연결된 부품
        for net in nets:
            for conn in net.get("connections", []):
                connected_parts.add(conn.get("part"))
        
        # 🔍 디버그: connected_parts 확인
        print(f"[DEBUG] connected_parts from nets: {connected_parts}")
        
        # 📌 중요: wires나 labels가 있으면 연결성이 확인된 것
        has_wires = len(wires) > 0
        has_labels = len(labels) > 0
        has_power = len(power_nets) > 0
        
        print(f"[DEBUG] has_wires: {has_wires}, has_labels: {has_labels}, has_power: {has_power}")

        # 🛠️ Fallback: KiCad SCH에는 명시적 net 섹션이 없는 경우가 많아
        # 같은 시트 내 부품을 한 덩어리로 간주해 고립 부품 오탐을 줄인다.
        if not nets:
            sheet_groups = {}
            for part in parts:
                part_name = part.get("name") or part.get("reference")
                if not part_name or part_name.startswith("#"):
                    continue  # 전원/플래그 심볼 제외

                path = part.get("path", "")
                sheet_path = "/".join(path.split("/")[:-1]) if "/" in path else (path or "root")
                sheet_groups.setdefault(sheet_path, []).append(part_name)

            grouped_parts = set()
            for group in sheet_groups.values():
                if len(group) >= 2:
                    grouped_parts.update(group)

            if grouped_parts:
                connected_parts.update(grouped_parts)
                print(f"[DEBUG] Fallback sheet-based connectivity used for {len(grouped_parts)} parts")
        
        for part in parts:
            part_name = part.get("name")
            part_type = part.get("type")
            
            # 제외할 심볼: #로 시작하는 power/flag 심볼
            if part_name and part_name.startswith("#"):
                continue  # #PWR, #FLG 등은 검사 대상에서 제외
            
            if part_type in ["power_symbol", "power", "gnd", "flag"]:
                continue  # 기타 파워 심볼도 제외
            
            # 📌 정확한 연결성 검사 로직:
            # 1. part_name이 nets에 명시적으로 연결되어 있으면 → 연결됨
            # 2. 그렇지 않으면 → 고립된 부품으로 보고
            # (wires/labels의 존재 여부만으로는 개별 부품 연결 여부를 판단할 수 없음)
            is_explicitly_connected = part_name in connected_parts
            
            if not is_explicitly_connected:
                result["connectivity"].append({
                    "type": "unconnected_part",
                    "category": "logical",
                    "subcategory": "connectivity",
                    "severity": CircuitValidator.SEVERITY_ERROR,
                    "title": "고립된 부품",
                    "message": f"부품 '{part_name}'이(가) 회로에 연결되지 않았습니다",
                    "description": "부품이 어떤 네트에도 연결되어 있지 않습니다",
                    "suggestion": "부품을 회로에 연결하거나 제거하세요",
                    "location": part_name,
                    "component": part_name,
                    "impact": "부품이 동작하지 않음",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "heuristic",
                    "confidence": "high"
                })
        
        return result
    
    # ==================== 구조적 오류: IPC 표준 기반 ====================
    
    @staticmethod
    def _check_component_selection(data: Dict) -> List[Dict]:
        """부품 선택 - IPC 표준 + 설계 규칙"""
        issues = []
        parts = data.get("parts", [])
        
        # 1. 부품 값 미지정 (IPC-2221)
        for part in parts:
            part_type = part.get("type")
            if part_type in ["resistor", "capacitor", "inductor"]:
                value = part.get("value", "").strip()
                if not value:
                    issues.append({
                        "type": "missing_value",
                        "category": "structural",
                        "subcategory": "component_selection",
                        "severity": CircuitValidator.SEVERITY_WARNING,
                        "title": "부품 값 미지정",
                        "message": f"{part['name']}: {part_type} 값이 지정되지 않았습니다",
                        "description": "BOM 생성 및 제조 시 정확한 부품 값이 필요합니다",
                        "suggestion": f"적절한 {part_type} 값을 지정하세요",
                        "location": part['name'],
                        "component": part['name'],
                        "impact": "BOM 오류, 제조 불가",
                        "source": "IPC-2221: Component Values",
                        "validation_level": "standard",
                        "confidence": "high"
                    })
        
        # 2. 0Ω 저항 사용
        for part in parts:
            if part.get("type") == "resistor":
                value = part.get("value", "").upper()
                if value in ["0", "0R", "0Ω", "0OHM"]:
                    issues.append({
                        "type": "zero_ohm_resistor",
                        "category": "structural",
                        "subcategory": "component_selection",
                        "severity": CircuitValidator.SEVERITY_INFO,
                        "title": "0Ω 저항 사용",
                        "message": f"{part['name']}: 0Ω 저항이 사용되었습니다",
                        "description": "0Ω 저항은 점퍼 대용 또는 전류 측정용으로 사용됩니다",
                        "suggestion": "의도한 사용인지 확인하세요",
                        "location": part['name'],
                        "component": part['name'],
                        "impact": "없음 (의도된 사용일 수 있음)",
                        "source": CircuitValidator.SOURCE_HEURISTIC,
                        "validation_level": "info",
                        "confidence": "low"
                    })
        
        return issues
    
    @staticmethod
    def _check_net_naming(data: Dict) -> List[Dict]:
        """네트 명명 규칙 - 설계 모범 사례"""
        issues = []
        nets = data.get("nets", [])
        net_names = [net.get("name") for net in nets]
        
        # 네트명 중복
        seen = set()
        duplicates = set()
        for name in net_names:
            if name in seen:
                duplicates.add(name)
            seen.add(name)
        
        for dup in duplicates:
            issues.append({
                "type": "duplicate_net_name",
                "category": "structural",
                "subcategory": "net_naming",
                "severity": CircuitValidator.SEVERITY_ERROR,
                "title": "네트명 중복",
                "message": f"네트명 '{dup}'이(가) 중복되었습니다",
                "description": "동일한 네트명은 설계 오류를 유발합니다",
                "suggestion": "각 네트에 고유한 이름을 부여하세요",
                "location": dup,
                "impact": "의도하지 않은 연결",
                "source": "설계 규칙: Unique Net Names",
                "validation_level": "standard",
                "confidence": "high"
            })
        
        return issues
    
    @staticmethod
    def _check_footprint(data: Dict) -> List[Dict]:
        """풋프린트 - IPC-7351 표준"""
        issues = []
        parts = data.get("parts", [])
        
        for part in parts:
            ref = part.get("name") or part.get("reference", "")
            if part.get("type") in ["power", "gnd", "power_symbol"]:
                continue
            if isinstance(ref, str) and ref.startswith("#"):
                continue
            
            footprint = part.get("footprint", "").strip()
            if not footprint:
                issues.append({
                    "type": "missing_footprint",
                    "category": "structural",
                    "subcategory": "footprint",
                    "severity": CircuitValidator.SEVERITY_WARNING,
                    "title": "풋프린트 미지정",
                    "message": f"{part['name']}: 풋프린트가 지정되지 않았습니다",
                    "description": "PCB 레이아웃 시 풋프린트 정보가 필요합니다",
                    "suggestion": "IPC-7351 표준 풋프린트를 선택하세요",
                    "location": part['name'],
                    "component": part['name'],
                    "impact": "PCB 레이아웃 불가",
                    "source": "IPC-7351: Land Pattern Standard",
                    "validation_level": "standard",
                    "confidence": "high"
                })
        
        return issues
    
    @staticmethod
    def _check_design_rules(data: Dict) -> List[Dict]:
        """설계 규칙 - IPC-2221"""
        issues = []
        parts = data.get("parts", [])
        stats = data.get("statistics", {})
        
        # LED 전류 제한 저항
        led_count = stats.get("component_types", {}).get("led", 0)
        resistor_count = stats.get("component_types", {}).get("resistor", 0)
        
        if led_count > 0 and resistor_count < led_count:
            issues.append({
                "type": "led_current_limiting",
                "category": "structural",
                "subcategory": "design_rules",
                "severity": CircuitValidator.SEVERITY_WARNING,
                "title": "LED 전류 제한 저항 부족",
                "message": f"LED {led_count}개에 비해 저항이 부족합니다",
                "description": "LED는 과전류 방지를 위해 직렬 저항이 필수입니다",
                "suggestion": "각 LED에 220Ω~1kΩ 저항을 추가하세요",
                "location": "LED 회로",
                "impact": "LED 손상 가능",
                "source": "전자회로 설계 원칙",
                "validation_level": "heuristic",
                "confidence": "medium"
            })
        
        return issues
    
    @staticmethod
    def _check_pcb_connectivity(data: Dict) -> List[Dict]:
        """PCB 연결성"""
        issues = []
        signals = data.get("signals", [])
        
        for signal in signals:
            if signal.get("wire_count", 0) == 0:
                issues.append({
                    "type": "unrouted_signal",
                    "category": "logical",
                    "subcategory": "connectivity",
                    "severity": CircuitValidator.SEVERITY_ERROR,
                    "title": "미배선 신호",
                    "message": f"신호 '{signal['name']}'이(가) 배선되지 않았습니다",
                    "description": "PCB에서 연결되지 않은 신호가 있습니다",
                    "suggestion": "자동 라우팅 또는 수동 배선 필요",
                    "location": signal['name'],
                    "impact": "회로 동작 불가",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "heuristic",
                    "confidence": "high"
                })
        
        return issues
    
    @staticmethod
    def _check_pcb_design_rules(data: Dict) -> List[Dict]:
        """PCB 설계 규칙 - IPC-2221"""
        issues = []
        stats = data.get("statistics", {})
        
        total_vias = stats.get("total_vias", 0)
        if total_vias > 200:
            issues.append({
                "type": "excessive_vias",
                "category": "structural",
                "subcategory": "design_rules",
                "severity": CircuitValidator.SEVERITY_WARNING,
                "title": "Via 과다",
                "message": f"Via가 {total_vias}개로 많습니다",
                "description": "과도한 Via는 제조 비용과 신호 품질에 영향을 줍니다",
                "suggestion": "부품 배치 최적화로 Via 수 감소",
                "location": "PCB 전체",
                "impact": "제조 비용 증가",
                "source": "IPC-2221: Via Guidelines",
                "validation_level": "standard",
                "confidence": "medium"
            })
        
        return issues
    
    @staticmethod
    def _calculate_summary(logical_errors: Dict, structural_errors: Dict) -> Dict:
        """통계 요약"""
        all_issues = []
        
        for category_issues in logical_errors.values():
            all_issues.extend(category_issues)
        
        for category_issues in structural_errors.values():
            all_issues.extend(category_issues)
        
        critical_count = sum(1 for i in all_issues if i.get("severity") == CircuitValidator.SEVERITY_CRITICAL)
        error_count = sum(1 for i in all_issues if i.get("severity") == CircuitValidator.SEVERITY_ERROR)
        warning_count = sum(1 for i in all_issues if i.get("severity") == CircuitValidator.SEVERITY_WARNING)
        info_count = sum(1 for i in all_issues if i.get("severity") == CircuitValidator.SEVERITY_INFO)
        
        if critical_count > 0:
            overall_status = "critical"
        elif error_count > 0:
            overall_status = "error"
        elif warning_count > 3:
            overall_status = "warning"
        elif warning_count > 0:
            overall_status = "caution"
        else:
            overall_status = "good"
        
        return {
            "total_critical": critical_count,
            "total_errors": error_count,
            "total_warnings": warning_count,
            "total_info": info_count,
            "total_issues": len(all_issues),
            "has_critical": critical_count > 0,
            "overall_status": overall_status,
            # 🆕 기존 필드명 호환성
            "error_count": critical_count + error_count,  # critical도 error로 취급
            "warning_count": warning_count,
            "info_count": info_count
        }
    
    @staticmethod
    def _detect_wire_short_by_coordinates(parts: List[Dict], wires: List[Dict], labels: List[Dict]) -> Dict:
        """
        🆕 좌표 기반 전원 쇼트 감지
        VCC와 GND 심볼의 위치를 추적하고, 와이어로 연결되어 있는지 확인
        """
        # 1. VCC/GND 심볼 찾기
        power_symbols = {}  # {type: [(x, y), ...]}
        
        for part in parts:
            part_type = part.get("type", "").lower()
            value = part.get("value", "").upper()
            reference = part.get("reference", "").upper()
            pos = part.get("position", {})
            x, y = pos.get("x", 0), pos.get("y", 0)
            
            # 방법 1: power_symbol, power, gnd 타입
            if part_type in ["power_symbol", "power", "gnd"]:
                if any(kw in value for kw in ["VCC", "VDD", "+5V", "+3V"]):
                    power_symbols.setdefault("VCC", []).append((x, y))
                elif any(kw in value for kw in ["GND", "VSS", "AGND"]):
                    power_symbols.setdefault("GND", []).append((x, y))
            
            # 방법 2: Regulator (LDO) 출력을 VCC로 간주 (L7805, AMS1117 등)
            elif any(reg in value for reg in ["L7805", "L7806", "AMS1117", "LDO", "REGULATOR"]):
                power_symbols.setdefault("VCC", []).append((x, y))
            
            # 방법 3: Reference 기반 (예: #PWR01 은 GND)
            elif reference.startswith("#PWR"):
                if any(kw in value for kw in ["GND", "VSS"]):
                    power_symbols.setdefault("GND", []).append((x, y))
        
        # 2. 라벨에서도 전원 심볼 찾기
        for label in labels:
            label_name = label.get("name", "").upper()
            pos = label.get("position", {})
            x, y = pos.get("x", 0), pos.get("y", 0)
            
            if any(kw in label_name for kw in ["VCC", "VDD", "+5V"]):
                power_symbols.setdefault("VCC", []).append((x, y))
            elif any(kw in label_name for kw in ["GND", "VSS"]):
                power_symbols.setdefault("GND", []).append((x, y))
        
        print(f"[DEBUG] Power symbols found: VCC={len(power_symbols.get('VCC', []))}, GND={len(power_symbols.get('GND', []))}")
        print(f"[DEBUG] Power symbols details: VCC={power_symbols.get('VCC', [])}, GND={power_symbols.get('GND', [])}")
        print(f"[DEBUG] Wires found: {len(wires)}")
        print(f"[DEBUG] Wire details: {wires}")
        
        if "VCC" not in power_symbols or "GND" not in power_symbols:
            return None
        
        # 3. 와이어로 VCC와 GND가 연결되어 있는지 확인
        vcc_coords = set(power_symbols["VCC"])
        gnd_coords = set(power_symbols["GND"])
        
        for wire in wires:
            points = wire.get("points", [])
            if len(points) < 2:
                continue
            
            # 와이어의 모든 좌표
            wire_coords = set((float(p["x"]), float(p["y"])) for p in points)
            
            print(f"[DEBUG] Wire coords: {wire_coords}")
            print(f"[DEBUG] VCC coords: {vcc_coords}")
            print(f"[DEBUG] GND coords: {gnd_coords}")
            
            # VCC와 GND가 같은 와이어에 연결되어 있는지 확인 (근처 좌표도 체크)
            has_vcc = any(vc in wire_coords for vc in vcc_coords) or \
                      any(_is_nearby(vc, wc) for vc in vcc_coords for wc in wire_coords)
            has_gnd = any(gc in wire_coords for gc in gnd_coords) or \
                      any(_is_nearby(gc, wc) for gc in gnd_coords for wc in wire_coords)
            
            print(f"[DEBUG] has_vcc={has_vcc}, has_gnd={has_gnd}")
            
            if has_vcc and has_gnd:
                return {
                    "type": "power_short_wire",
                    "category": "logical",
                    "subcategory": "power_issues",
                    "severity": CircuitValidator.SEVERITY_CRITICAL,
                    "title": "🔥 전원 단락 (Wire Short)",
                    "message": "VCC와 GND가 와이어로 직접 연결되었습니다",
                    "description": "좌표 분석 결과, 전원과 그라운드가 같은 와이어에 연결되어 있습니다",
                    "suggestion": "회로도에서 VCC-GND 사이의 와이어를 제거하세요",
                    "location": f"Wire: {points[0]} → {points[-1]}",
                    "impact": "🚨 회로 파손, 화재 위험",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "coordinate_analysis",
                    "confidence": "high"
                }
        
        return None
    
    @staticmethod
    def _detect_output_conflict_by_coordinates(parts: List[Dict], wires: List[Dict]) -> Dict:
        """
        좌표 기반 출력 충돌 감지 (Output Conflict)
        와이어의 양쪽 끝점이 모두 IC의 출력 핀 근처에 있으면 출력 충돌
        """
        if not parts or not wires:
            print("[DEBUG] No parts or wires for output conflict check")
            return None
        
        # 모든 IC 추출
        all_ics = []
        for part in parts:
            part_type = part.get("type", "").lower()
            
            # IC 또는 MCU 타입만 대상
            if part_type in ["ic", "mcu"]:
                position = part.get("position", {})
                x = position.get("x") if isinstance(position, dict) else part.get("x")
                y = position.get("y") if isinstance(position, dict) else part.get("y")
                
                if x is not None and y is not None:
                    all_ics.append({
                        "name": part.get("name", part.get("reference", "IC")),
                        "x": float(x),
                        "y": float(y)
                    })
        
        print(f"[DEBUG output_conflict] Total ICs found: {len(all_ics)}")
        
        if not all_ics:
            return None
        
        # 각 와이어 검사
        for wire in wires:
            points = wire.get("points", [])
            if len(points) < 2:
                continue
            
            # 와이어의 시작점과 끝점
            start_pt = points[0]
            end_pt = points[-1]
            
            start_x = float(start_pt.get("x", 0))
            start_y = float(start_pt.get("y", 0))
            end_x = float(end_pt.get("x", 0))
            end_y = float(end_pt.get("y", 0))
            
            print(f"[DEBUG output_conflict] Wire: ({start_x},{start_y}) -> ({end_x},{end_y})")
            
            # 양쪽 끝점이 모두 IC 근처에 있는지 확인
            threshold = 15.0
            
            start_near_ic = False
            end_near_ic = False
            start_ic_name = None
            end_ic_name = None
            
            for ic in all_ics:
                # 시작점이 이 IC 근처에 있는가?
                dist_start = ((start_x - ic["x"]) ** 2 + (start_y - ic["y"]) ** 2) ** 0.5
                if dist_start < threshold:
                    start_near_ic = True
                    start_ic_name = ic["name"]
                
                # 끝점이 이 IC 근처에 있는가?
                dist_end = ((end_x - ic["x"]) ** 2 + (end_y - ic["y"]) ** 2) ** 0.5
                if dist_end < threshold:
                    end_near_ic = True
                    end_ic_name = ic["name"]
            
            print(f"[DEBUG output_conflict] start_near_ic={start_near_ic}({start_ic_name}), end_near_ic={end_near_ic}({end_ic_name})")
            
            # 양쪽 끝점이 모두 IC 근처 = 출력 충돌
            if start_near_ic and end_near_ic:
                print(f"[DEBUG output_conflict] **OUTPUT CONFLICT DETECTED**")
                return {
                    "type": "output_conflict_wire",
                    "category": "logical",
                    "subcategory": "signal_flow",
                    "severity": CircuitValidator.SEVERITY_CRITICAL,
                    "title": "⚡ 출력 충돌 (Output Conflict)",
                    "message": f"IC {start_ic_name}과 {end_ic_name}의 출력 핀이 같은 와이어에 연결됨",
                    "description": "두 개 이상의 출력 핀이 같은 와이어에 연결되면 신호 충돌이 발생합니다",
                    "suggestion": "출력 핀 중 하나를 제거하거나 버퍼/AND 게이트를 추가하세요",
                    "location": f"Wire: ({start_x},{start_y}) -> ({end_x},{end_y})",
                    "impact": "🚨 부품 손상, 회로 오동작",
                    "source": CircuitValidator.SOURCE_HEURISTIC,
                    "validation_level": "coordinate_analysis",
                    "confidence": "high"
                }
        
        print(f"[DEBUG output_conflict] No output conflicts found")
        return None
