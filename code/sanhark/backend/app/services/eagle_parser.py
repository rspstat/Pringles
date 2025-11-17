"""
Eagle XML 파서
.sch (회로도)와 .brd (PCB) 파일을 파싱하여 구조화된 데이터로 변환
"""
import xml.etree.ElementTree as ET
from typing import Dict, List, Any, Optional


class EagleParser:
    """Eagle CAD 파일 파서"""
    
    @staticmethod
    def parse_sch_file(content: str) -> Dict[str, Any]:
        """
        .sch (회로도) 파일 파싱
        
        Returns:
            {
                "file_type": "schematic",
                "parts": [...],
                "nets": [...],
                "statistics": {...}
            }
        """
        try:
            root = ET.fromstring(content)
            
            # Parts 추출
            parts = EagleParser._extract_parts(root)
            
            # Nets (연결) 추출
            nets = EagleParser._extract_nets(root)
            
            # 전원 네트 식별
            power_nets = EagleParser._identify_power_nets(nets)
            
            # 통계 계산
            stats = EagleParser._calculate_sch_statistics(parts, nets)
            
            return {
                "file_type": "schematic",
                "parts": parts,
                "nets": nets,
                "power_nets": power_nets,
                "statistics": stats,
                "raw_structure": {
                    "has_parts": len(parts) > 0,
                    "has_nets": len(nets) > 0
                }
            }
        except ET.ParseError as e:
            return {
                "error": f"XML 파싱 오류: {str(e)}",
                "file_type": "schematic"
            }
        except Exception as e:
            return {
                "error": f"파일 분석 오류: {str(e)}",
                "file_type": "schematic"
            }
    
    @staticmethod
    def parse_brd_file(content: str) -> Dict[str, Any]:
        """
        .brd (PCB 레이아웃) 파일 파싱
        
        Returns:
            {
                "file_type": "pcb",
                "elements": [...],
                "signals": [...],
                "statistics": {...}
            }
        """
        try:
            root = ET.fromstring(content)
            
            # Elements (부품 배치) 추출
            elements = EagleParser._extract_elements(root)
            
            # Signals (배선) 추출
            signals = EagleParser._extract_signals(root)
            
            # Design Rules 추출
            design_rules = EagleParser._extract_design_rules(root)
            
            # 통계 계산
            stats = EagleParser._calculate_brd_statistics(elements, signals)
            
            return {
                "file_type": "pcb",
                "elements": elements,
                "signals": signals,
                "design_rules": design_rules,
                "statistics": stats,
                "raw_structure": {
                    "has_elements": len(elements) > 0,
                    "has_signals": len(signals) > 0
                }
            }
        except ET.ParseError as e:
            return {
                "error": f"XML 파싱 오류: {str(e)}",
                "file_type": "pcb"
            }
        except Exception as e:
            return {
                "error": f"파일 분석 오류: {str(e)}",
                "file_type": "pcb"
            }
    
    @staticmethod
    def _extract_parts(root: ET.Element) -> List[Dict[str, Any]]:
        """회로도에서 부품 정보 추출"""
        parts = []
        
        # <schematic><parts><part> 경로
        schematic = root.find('.//schematic')
        if schematic is None:
            return parts
        
        parts_section = schematic.find('.//parts')
        if parts_section is None:
            return parts
        
        for part in parts_section.findall('part'):
            part_info = {
                "name": part.get('name', ''),
                "library": part.get('library', ''),
                "deviceset": part.get('deviceset', ''),
                "device": part.get('device', ''),
                "value": part.get('value', ''),
                "technology": part.get('technology', ''),
                "type": EagleParser._identify_component_type(part.get('name', ''))
            }
            parts.append(part_info)
        
        return parts
    
    @staticmethod
    def _extract_nets(root: ET.Element) -> List[Dict[str, Any]]:
        """회로도에서 네트(연결) 정보 추출"""
        nets = []
        
        nets_section = root.find('.//nets')
        if nets_section is None:
            return nets
        
        for net in nets_section.findall('net'):
            net_name = net.get('name', '')
            connections = []
            
            # 각 segment에서 연결 정보 추출
            for segment in net.findall('segment'):
                for pinref in segment.findall('pinref'):
                    connections.append({
                        "part": pinref.get('part', ''),
                        "gate": pinref.get('gate', ''),
                        "pin": pinref.get('pin', '')
                    })
            
            nets.append({
                "name": net_name,
                "class": net.get('class', '0'),
                "connections": connections,
                "connection_count": len(connections)
            })
        
        return nets
    
    @staticmethod
    def _identify_power_nets(nets: List[Dict]) -> List[str]:
        """전원 네트 식별"""
        power_keywords = [
            'VCC', 'VDD', 'VEE', 'VSS',
            'GND', 'AGND', 'DGND',
            '+5V', '+3.3V', '+12V', '+24V',
            '-5V', '-12V', '-24V',
            'VBAT', 'VBUS', 'VIN'
        ]
        
        power_nets = []
        for net in nets:
            net_name = net.get('name', '').upper()
            for keyword in power_keywords:
                if keyword in net_name:
                    power_nets.append(net['name'])
                    break
        
        return power_nets
    
    @staticmethod
    def _extract_elements(root: ET.Element) -> List[Dict[str, Any]]:
        """PCB에서 부품 배치 정보 추출"""
        elements = []
        
        elements_section = root.find('.//elements')
        if elements_section is None:
            return elements
        
        for element in elements_section.findall('element'):
            element_info = {
                "name": element.get('name', ''),
                "library": element.get('library', ''),
                "package": element.get('package', ''),
                "value": element.get('value', ''),
                "x": float(element.get('x', 0)),
                "y": float(element.get('y', 0)),
                "rotation": element.get('rot', 'R0'),
                "type": EagleParser._identify_component_type(element.get('name', ''))
            }
            elements.append(element_info)
        
        return elements
    
    @staticmethod
    def _extract_signals(root: ET.Element) -> List[Dict[str, Any]]:
        """PCB에서 신호(배선) 정보 추출"""
        signals = []
        
        signals_section = root.find('.//signals')
        if signals_section is None:
            return signals
        
        for signal in signals_section.findall('signal'):
            signal_name = signal.get('name', '')
            wires = []
            vias = []
            
            # Wire (트레이스) 정보
            for wire in signal.findall('wire'):
                wires.append({
                    "x1": float(wire.get('x1', 0)),
                    "y1": float(wire.get('y1', 0)),
                    "x2": float(wire.get('x2', 0)),
                    "y2": float(wire.get('y2', 0)),
                    "width": float(wire.get('width', 0)),
                    "layer": wire.get('layer', '')
                })
            
            # Via 정보
            for via in signal.findall('via'):
                vias.append({
                    "x": float(via.get('x', 0)),
                    "y": float(via.get('y', 0)),
                    "extent": via.get('extent', ''),
                    "drill": float(via.get('drill', 0))
                })
            
            signals.append({
                "name": signal_name,
                "wires": wires,
                "vias": vias,
                "wire_count": len(wires),
                "via_count": len(vias)
            })
        
        return signals
    
    @staticmethod
    def _extract_design_rules(root: ET.Element) -> Dict[str, Any]:
        """PCB 디자인 룰 추출"""
        design_rules = {}
        
        rules_section = root.find('.//designrules')
        if rules_section is None:
            return design_rules
        
        for param in rules_section.findall('param'):
            name = param.get('name', '')
            value = param.get('value', '')
            design_rules[name] = value
        
        return design_rules
    
    @staticmethod
    def _identify_component_type(name: str) -> str:
        """부품명으로 타입 식별"""
        if not name:
            return "unknown"
        
        prefix = name[0].upper()
        
        type_map = {
            'R': 'resistor',
            'C': 'capacitor',
            'L': 'inductor',
            'D': 'diode',
            'Q': 'transistor',
            'U': 'ic',
            'J': 'connector',
            'K': 'relay',
            'LED': 'led',
            'SW': 'switch',
            'BT': 'battery',
            'X': 'crystal',
            'Y': 'crystal',
            'F': 'fuse',
            'T': 'transformer'
        }
        
        # LED 특수 처리
        if name.upper().startswith('LED'):
            return 'led'
        
        return type_map.get(prefix, 'other')
    
    @staticmethod
    def _calculate_sch_statistics(parts: List[Dict], nets: List[Dict]) -> Dict[str, Any]:
        """회로도 통계 계산"""
        # 부품 타입별 카운트
        type_counts = {}
        for part in parts:
            part_type = part.get('type', 'unknown')
            type_counts[part_type] = type_counts.get(part_type, 0) + 1
        
        # 네트 연결 분석
        total_connections = sum(net.get('connection_count', 0) for net in nets)
        
        return {
            "total_parts": len(parts),
            "total_nets": len(nets),
            "total_connections": total_connections,
            "component_types": type_counts,
            "average_connections_per_net": round(total_connections / len(nets), 2) if nets else 0
        }
    
    @staticmethod
    def _calculate_brd_statistics(elements: List[Dict], signals: List[Dict]) -> Dict[str, Any]:
        """PCB 통계 계산"""
        # 부품 타입별 카운트
        type_counts = {}
        for element in elements:
            elem_type = element.get('type', 'unknown')
            type_counts[elem_type] = type_counts.get(elem_type, 0) + 1
        
        # 배선 통계
        total_wires = sum(signal.get('wire_count', 0) for signal in signals)
        total_vias = sum(signal.get('via_count', 0) for signal in signals)
        
        # 평균 트레이스 길이 계산
        total_length = 0
        wire_count = 0
        for signal in signals:
            for wire in signal.get('wires', []):
                import math
                dx = wire['x2'] - wire['x1']
                dy = wire['y2'] - wire['y1']
                length = math.sqrt(dx**2 + dy**2)
                total_length += length
                wire_count += 1
        
        avg_trace_length = round(total_length / wire_count, 2) if wire_count > 0 else 0
        
        return {
            "total_elements": len(elements),
            "total_signals": len(signals),
            "total_wires": total_wires,
            "total_vias": total_vias,
            "component_types": type_counts,
            "average_trace_length_mm": avg_trace_length
        }


def parse_eagle_file(content: str, file_extension: str) -> Dict[str, Any]:
    """
    Eagle 파일 확장자에 따라 적절한 파서 호출
    
    Args:
        content: 파일 내용
        file_extension: '.sch' 또는 '.brd'
    
    Returns:
        파싱된 구조화된 데이터
    """
    parser = EagleParser()
    
    if file_extension.lower() == '.sch':
        return parser.parse_sch_file(content)
    elif file_extension.lower() == '.brd':
        return parser.parse_brd_file(content)
    else:
        return {
            "error": f"지원하지 않는 파일 형식: {file_extension}",
            "file_type": "unknown"
        }
