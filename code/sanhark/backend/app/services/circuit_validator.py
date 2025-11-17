"""
회로 검증기
파싱된 회로 데이터에서 오류 및 경고 검출
"""
from typing import Dict, List, Any


class CircuitValidator:
    """회로 검증 및 오류 검출"""
    
    # 심각도 레벨
    SEVERITY_ERROR = "error"
    SEVERITY_WARNING = "warning"
    SEVERITY_INFO = "info"
    
    @staticmethod
    def validate(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        회로 데이터 검증
        
        Returns:
            {
                "errors": [...],
                "warnings": [...],
                "info": [...],
                "summary": {...}
            }
        """
        errors = []
        warnings = []
        info = []
        
        file_type = parsed_data.get("file_type")
        
        if file_type == "schematic":
            errors.extend(CircuitValidator._validate_schematic(parsed_data))
            warnings.extend(CircuitValidator._check_schematic_warnings(parsed_data))
            info.extend(CircuitValidator._check_schematic_best_practices(parsed_data))
        
        elif file_type == "pcb":
            errors.extend(CircuitValidator._validate_pcb(parsed_data))
            warnings.extend(CircuitValidator._check_pcb_warnings(parsed_data))
            info.extend(CircuitValidator._check_pcb_best_practices(parsed_data))
        
        return {
            "errors": errors,
            "warnings": warnings,
            "info": info,
            "summary": {
                "error_count": len(errors),
                "warning_count": len(warnings),
                "info_count": len(info),
                "overall_status": CircuitValidator._determine_overall_status(errors, warnings)
            }
        }
    
    @staticmethod
    def _validate_schematic(data: Dict) -> List[Dict]:
        """회로도 필수 검증 (에러)"""
        errors = []
        
        parts = data.get("parts", [])
        nets = data.get("nets", [])
        power_nets = data.get("power_nets", [])
        
        # 1. 전원 네트 확인
        has_vcc = any('VCC' in net.upper() or 'VDD' in net.upper() for net in power_nets)
        has_gnd = any('GND' in net.upper() or 'VSS' in net.upper() for net in power_nets)
        
        if not has_vcc and len(parts) > 1:  # 부품이 2개 이상인데 전원이 없으면
            errors.append({
                "type": "power_missing",
                "severity": CircuitValidator.SEVERITY_ERROR,
                "title": "전원 네트 누락",
                "message": "회로에 전원 네트(VCC/VDD)가 발견되지 않았습니다",
                "suggestion": "IC 및 능동 소자에 전원 공급을 추가하세요",
                "location": "전체 회로"
            })
        
        if not has_gnd and len(parts) > 1:
            errors.append({
                "type": "ground_missing",
                "severity": CircuitValidator.SEVERITY_ERROR,
                "title": "그라운드 네트 누락",
                "message": "회로에 그라운드 네트(GND)가 발견되지 않았습니다",
                "suggestion": "모든 회로는 기준 전위(GND)가 필요합니다",
                "location": "전체 회로"
            })
        
        # 2. 연결되지 않은 부품 확인
        connected_parts = set()
        for net in nets:
            for conn in net.get("connections", []):
                connected_parts.add(conn.get("part"))
        
        for part in parts:
            part_name = part.get("name")
            if part_name not in connected_parts:
                errors.append({
                    "type": "unconnected_part",
                    "severity": CircuitValidator.SEVERITY_ERROR,
                    "title": "연결되지 않은 부품",
                    "message": f"부품 '{part_name}'이(가) 어떤 네트에도 연결되지 않았습니다",
                    "suggestion": "부품을 회로에 연결하거나 제거하세요",
                    "location": part_name,
                    "component": part_name
                })
        
        # 3. 단일 연결 네트 (개방 회로 가능성)
        for net in nets:
            if net.get("connection_count", 0) == 1:
                errors.append({
                    "type": "single_connection_net",
                    "severity": CircuitValidator.SEVERITY_ERROR,
                    "title": "개방 회로 의심",
                    "message": f"네트 '{net['name']}'에 연결이 하나만 있습니다",
                    "suggestion": "네트는 최소 2개의 핀을 연결해야 합니다",
                    "location": net['name']
                })
        
        return errors
    
    @staticmethod
    def _check_schematic_warnings(data: Dict) -> List[Dict]:
        """회로도 경고사항 체크"""
        warnings = []
        
        parts = data.get("parts", [])
        stats = data.get("statistics", {})
        
        # 1. IC가 있는데 디커플링 캐패시터 부족
        ic_count = stats.get("component_types", {}).get("ic", 0)
        cap_count = stats.get("component_types", {}).get("capacitor", 0)
        
        if ic_count > 0 and cap_count < ic_count:
            warnings.append({
                "type": "insufficient_decoupling",
                "severity": CircuitValidator.SEVERITY_WARNING,
                "title": "디커플링 캐패시터 부족",
                "message": f"IC {ic_count}개에 비해 캐패시터 {cap_count}개가 부족할 수 있습니다",
                "suggestion": "각 IC의 전원 핀 근처에 0.1uF 캐패시터를 배치하세요",
                "location": "전원 회로"
            })
        
        # 2. 부품 값이 명시되지 않은 경우
        for part in parts:
            if part.get("type") in ["resistor", "capacitor"] and not part.get("value"):
                warnings.append({
                    "type": "missing_value",
                    "severity": CircuitValidator.SEVERITY_WARNING,
                    "title": "부품 값 미지정",
                    "message": f"{part['name']}: 부품 값이 지정되지 않았습니다",
                    "suggestion": "적절한 저항/용량 값을 지정하세요",
                    "location": part['name'],
                    "component": part['name']
                })
        
        # 3. 0Ω 저항 사용
        for part in parts:
            if part.get("type") == "resistor" and part.get("value") in ["0", "0R", "0Ω"]:
                warnings.append({
                    "type": "zero_ohm_resistor",
                    "severity": CircuitValidator.SEVERITY_WARNING,
                    "title": "0Ω 저항 사용",
                    "message": f"{part['name']}: 0Ω 저항이 사용되었습니다",
                    "suggestion": "의도한 것인지 확인하세요. 점퍼 대용이나 전류 측정용으로 사용됩니다",
                    "location": part['name'],
                    "component": part['name']
                })
        
        return warnings
    
    @staticmethod
    def _check_schematic_best_practices(data: Dict) -> List[Dict]:
        """회로도 모범 사례 체크"""
        info = []
        
        parts = data.get("parts", [])
        stats = data.get("statistics", {})
        
        # 1. LED에 전류 제한 저항 확인
        led_count = stats.get("component_types", {}).get("led", 0)
        resistor_count = stats.get("component_types", {}).get("resistor", 0)
        
        if led_count > 0 and resistor_count < led_count:
            info.append({
                "type": "led_resistor",
                "severity": CircuitValidator.SEVERITY_INFO,
                "title": "LED 전류 제한 저항",
                "message": f"LED {led_count}개에 비해 저항이 부족할 수 있습니다",
                "suggestion": "각 LED에는 적절한 전류 제한 저항이 필요합니다",
                "location": "LED 회로"
            })
        
        # 2. 회로 복잡도 평가
        total_parts = stats.get("total_parts", 0)
        if total_parts > 50:
            info.append({
                "type": "circuit_complexity",
                "severity": CircuitValidator.SEVERITY_INFO,
                "title": "회로 복잡도",
                "message": f"부품 {total_parts}개로 구성된 복잡한 회로입니다",
                "suggestion": "모듈화를 고려하여 회로를 분할하면 관리가 용이합니다",
                "location": "전체 회로"
            })
        
        return info
    
    @staticmethod
    def _validate_pcb(data: Dict) -> List[Dict]:
        """PCB 필수 검증"""
        errors = []
        
        elements = data.get("elements", [])
        signals = data.get("signals", [])
        
        # 1. 라우팅되지 않은 신호 확인
        for signal in signals:
            if signal.get("wire_count", 0) == 0:
                errors.append({
                    "type": "unrouted_signal",
                    "severity": CircuitValidator.SEVERITY_ERROR,
                    "title": "미배선 신호",
                    "message": f"신호 '{signal['name']}'이(가) 배선되지 않았습니다",
                    "suggestion": "PCB 자동 라우팅을 실행하거나 수동으로 배선하세요",
                    "location": signal['name']
                })
        
        return errors
    
    @staticmethod
    def _check_pcb_warnings(data: Dict) -> List[Dict]:
        """PCB 경고사항"""
        warnings = []
        
        stats = data.get("statistics", {})
        
        # 1. Via 개수 과다
        total_vias = stats.get("total_vias", 0)
        if total_vias > 100:
            warnings.append({
                "type": "excessive_vias",
                "severity": CircuitValidator.SEVERITY_WARNING,
                "title": "Via 과다",
                "message": f"Via가 {total_vias}개로 많습니다",
                "suggestion": "불필요한 Via를 줄이면 제조 비용과 신호 품질을 개선할 수 있습니다",
                "location": "PCB 전체"
            })
        
        # 2. 트레이스 길이
        avg_trace = stats.get("average_trace_length_mm", 0)
        if avg_trace > 50:
            warnings.append({
                "type": "long_traces",
                "severity": CircuitValidator.SEVERITY_WARNING,
                "title": "긴 트레이스",
                "message": f"평균 트레이스 길이가 {avg_trace}mm로 깁니다",
                "suggestion": "부품 배치를 최적화하여 트레이스 길이를 줄이세요",
                "location": "PCB 배선"
            })
        
        return warnings
    
    @staticmethod
    def _check_pcb_best_practices(data: Dict) -> List[Dict]:
        """PCB 모범 사례"""
        info = []
        
        stats = data.get("statistics", {})
        
        # PCB 크기 정보
        elements = data.get("elements", [])
        if elements:
            info.append({
                "type": "pcb_info",
                "severity": CircuitValidator.SEVERITY_INFO,
                "title": "PCB 정보",
                "message": f"총 {stats.get('total_elements', 0)}개의 부품이 배치되었습니다",
                "suggestion": "제조 전 DRC(Design Rule Check)를 실행하세요",
                "location": "PCB 전체"
            })
        
        return info
    
    @staticmethod
    def _determine_overall_status(errors: List, warnings: List) -> str:
        """전체 상태 판단"""
        if len(errors) > 0:
            return "error"
        elif len(warnings) > 3:
            return "warning"
        elif len(warnings) > 0:
            return "caution"
        else:
            return "good"
