"""
회로 검증기 - KiCad ERC 기반 객관적 검증
논리적 오류: KiCad ERC 결과 (객관적)
구조적 오류: IPC 표준 + 설계 규칙 (업계 표준)
"""
from typing import Dict, List, Any
import os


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
        
        # ==================== 논리적 오류: KiCad ERC 기반 ====================
        if file_path and file_type == "schematic":
            erc_errors = CircuitValidator._validate_with_erc(file_path, parsed_data)
            logical_errors["power_issues"] = erc_errors["power_issues"]
            logical_errors["connectivity"] = erc_errors["connectivity"]
            logical_errors["signal_flow"] = erc_errors["signal_flow"]
            logical_errors["pin_consistency"] = erc_errors["pin_consistency"]
        
        # ERC를 실행할 수 없는 경우 (파일 경로 없음) - 기본 분석
        if not file_path or not logical_errors["power_issues"]:
            fallback = CircuitValidator._basic_logical_check(parsed_data)
            if not logical_errors["power_issues"]:
                logical_errors["power_issues"] = fallback["power_issues"]
            if not logical_errors["connectivity"]:
                logical_errors["connectivity"] = fallback["connectivity"]
        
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
        
        # 1. 전원 네트 확인 (기본)
        has_vcc = any('VCC' in net.upper() or 'VDD' in net.upper() for net in power_nets)
        has_gnd = any('GND' in net.upper() or 'VSS' in net.upper() for net in power_nets)
        
        if not has_vcc and len(parts) > 1:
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
        
        if not has_gnd and len(parts) > 1:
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
        
        # 2. 연결되지 않은 부품
        connected_parts = set()
        for net in nets:
            for conn in net.get("connections", []):
                connected_parts.add(conn.get("part"))
        
        for part in parts:
            part_name = part.get("name")
            if part.get("type") in ["power", "gnd"]:
                continue
            
            if part_name not in connected_parts:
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
            if part.get("type") in ["power", "gnd"]:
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