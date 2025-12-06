from typing import Dict, List, Any
import re

class AdvancedValidator:
    """
    고급 논리 및 정량적 검증기
    - 소자 값 적절성 검증 (옴의 법칙 등)
    - 커패시터 내압 검증
    """

    @staticmethod
    def validate(data: Dict[str, Any]) -> List[Dict]:
        issues = []
        parts = data.get("parts", [])
        nets = data.get("nets", [])

        # 1. 소자 값 적절성 검증 (LED 저항 등)
        issues.extend(AdvancedValidator._check_component_values(parts, nets))
        
        # 2. 커패시터 내압 검증
        issues.extend(AdvancedValidator._check_capacitor_voltage(parts, nets))

        return issues

    @staticmethod
    def _parse_value(value_str: str) -> float:
        """ '10k' -> 10000.0, '220' -> 220.0 변환 """
        if not value_str: return 0.0
        val = value_str.upper().replace("OHM", "").replace("R", "").replace("Ω", "")
        multiplier = 1.0
        if "K" in val: multiplier = 1000.0
        elif "M" in val: multiplier = 1000000.0
        
        try:
            num_part = re.findall(r"[\d\.]+", val)[0]
            return float(num_part) * multiplier
        except:
            return 0.0

    @staticmethod
    def _parse_voltage(value_str: str) -> float:
        """ '10uF 6.3V' -> 6.3 변환 """
        if not value_str: return 0.0
        match = re.search(r"(\d+(\.\d+)?)\s*V", value_str.upper())
        if match:
            try:
                return float(match.group(1))
            except:
                return 0.0
        return 0.0

    @staticmethod
    def _check_component_values(parts: List[Dict], nets: List[Dict]) -> List[Dict]:
        """LED 저항 등 소자 값 검증"""
        issues = []
        for part in parts:
            if part.get("type") == "resistor":
                val = AdvancedValidator._parse_value(part.get("value", ""))
                # LED 저항 검증 예시 (50옴 미만 경고)
                if 0 < val < 50: 
                    issues.append({
                        "type": "value_warning",
                        "severity": "warning",
                        "title": "저항값 과소 (LED/전원 위험)",
                        "message": f"저항 {part.get('name', 'Unknown')}의 값이 {val}Ω으로 너무 작습니다.",
                        "suggestion": "LED 전류 제한용이라면 최소 100Ω 이상을 권장합니다.",
                        "location": part.get("name", "Unknown")
                    })
        return issues

    @staticmethod
    def _check_capacitor_voltage(parts: List[Dict], nets: List[Dict]) -> List[Dict]:
        """커패시터 내압 검증"""
        issues = []
        # 네트 이름에서 전압 추정
        net_voltages = {}
        for net in nets:
            name = net.get("name", "").upper()
            vol = AdvancedValidator._parse_voltage(name)
            if vol > 0: net_voltages[name] = vol
            elif "5V" in name or "VCC" in name: net_voltages[name] = 5.0
            elif "3V3" in name: net_voltages[name] = 3.3
            elif "12V" in name: net_voltages[name] = 12.0

        for part in parts:
            if part.get("type") in ["capacitor", "cp", "c"]:
                rated_vol = AdvancedValidator._parse_voltage(part.get("value", ""))
                if rated_vol == 0: continue

                ref = part.get("reference")
                # 부품이 연결된 네트 찾기
                for net in nets:
                    for conn in net.get("connections", []):
                        if conn.get("part") == ref:
                            n_name = net.get("name", "").upper()
                            if n_name in net_voltages and net_voltages[n_name] > rated_vol:
                                issues.append({
                                    "severity": "critical",
                                    "title": "커패시터 내압 초과 (폭발 위험)",
                                    "message": f"{ref} ({rated_vol}V)가 {n_name} ({net_voltages[n_name]}V)에 연결됨",
                                    "suggestion": f"내압을 {net_voltages[n_name] * 1.5}V 이상으로 변경하세요",
                                    "location": ref
                                })
        return issues