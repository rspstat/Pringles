"""
KiCad 파서
.kicad_sch (회로도)와 .kicad_pcb (PCB) 파일을 파싱하여 구조화된 데이터로 변환
S-expression 포맷 (KiCad v6+)
"""
import re
from typing import Dict, List, Any, Optional, Tuple


def _identify_component_type(reference: str) -> str:
    """부품 레퍼런스로 타입 식별 (모듈 레벨 함수)"""
    if not reference:
        return "unknown"
    
    # # 으로 시작하면 전원 심볼
    if reference.startswith('#'):
        return "power_symbol"
    
    # 첫 글자(들)로 타입 판별
    prefix = ""
    for char in reference:
        if char.isalpha():
            prefix += char
        else:
            break
    
    prefix = prefix.upper()
    
    type_map = {
        'R': 'resistor',
        'RV': 'potentiometer',
        'C': 'capacitor',
        'L': 'inductor',
        'D': 'diode',
        'Q': 'transistor',
        'U': 'ic',
        'IC': 'ic',
        'J': 'connector',
        'P': 'connector',
        'K': 'relay',
        'LED': 'led',
        'SW': 'switch',
        'BT': 'battery',
        'X': 'crystal',
        'Y': 'crystal',
        'F': 'fuse',
        'T': 'transformer',
        'JP': 'jumper',
        'TP': 'test_point',
        'FLG': 'flag',
        'PWR': 'power'
    }
    
    if prefix in type_map:
        return type_map[prefix]
    if prefix and prefix[0] in type_map:
        return type_map[prefix[0]]
    return 'other'


class SExpressionParser:
    """S-expression 파서"""
    
    @staticmethod
    def parse(content: str) -> List:
        """S-expression 문자열을 중첩 리스트로 변환"""
        tokens = SExpressionParser._tokenize(content)
        result, _ = SExpressionParser._parse_tokens(tokens, 0)
        return result
    
    @staticmethod
    def _tokenize(content: str) -> List[str]:
        """토큰화"""
        # 문자열 내 공백 보호를 위해 따옴표 처리
        tokens = []
        i = 0
        while i < len(content):
            char = content[i]
            
            if char in '()':
                tokens.append(char)
                i += 1
            elif char == '"':
                # 문자열 추출
                j = i + 1
                while j < len(content) and content[j] != '"':
                    if content[j] == '\\':
                        j += 2
                    else:
                        j += 1
                tokens.append(content[i:j+1])
                i = j + 1
            elif char.isspace():
                i += 1
            else:
                # 일반 토큰
                j = i
                while j < len(content) and content[j] not in '() \t\n\r"':
                    j += 1
                tokens.append(content[i:j])
                i = j
        
        return tokens
    
    @staticmethod
    def _parse_tokens(tokens: List[str], idx: int) -> Tuple[Any, int]:
        """토큰 리스트를 중첩 구조로 변환"""
        if idx >= len(tokens):
            return None, idx
        
        token = tokens[idx]
        
        if token == '(':
            result = []
            idx += 1
            while idx < len(tokens) and tokens[idx] != ')':
                item, idx = SExpressionParser._parse_tokens(tokens, idx)
                if item is not None:
                    result.append(item)
            return result, idx + 1  # ')' 건너뛰기
        elif token == ')':
            return None, idx + 1
        elif token.startswith('"') and token.endswith('"'):
            return token[1:-1], idx + 1  # 따옴표 제거
        else:
            # 숫자 변환 시도
            try:
                if '.' in token:
                    return float(token), idx + 1
                else:
                    return int(token), idx + 1
            except ValueError:
                return token, idx + 1


class KicadParser:
    """KiCad 파일 파서"""
    
    def parse_sch_file(self, content: str) -> Dict[str, Any]:
        """
        .kicad_sch (회로도) 파일 파싱
        
        Returns:
            {
                "file_type": "schematic",
                "version": str,
                "parts": [...],
                "sheets": [...],
                "power_nets": [...],
                "statistics": {...}
            }
        """
        try:
            parsed = SExpressionParser.parse(content)
            
            if not parsed or parsed[0] != 'kicad_sch':
                return {
                    "error": "유효한 KiCad 회로도 파일이 아닙니다",
                    "file_type": "schematic"
                }
            
            # 버전 추출
            version = self._find_value(parsed, 'version')
            
            # 부품 추출 (두 가지 방식 시도)
            # 1. symbol_instances (hierarchical 구조)
            parts = self._extract_symbol_instances(parsed)
            
            # 2. symbol 태그 (flat 구조) - symbol_instances가 없으면 시도
            if not parts:
                parts = self._extract_symbols(parsed)
            
            # 시트 정보 추출
            sheets = self._extract_sheets(parsed)
            
            # 전원 네트 식별
            power_nets = self._identify_power_nets(parts)

            # [신규 추가] 넷(Net) 정보 추출 (테스트 파일의 (net ...) 섹션 읽기)
            nets = self._extract_sch_nets(parsed)  # <--- 이 줄 추가!
            
            # 와이어/연결 추출 (있는 경우)
            wires = self._extract_wires(parsed)
            
            # 라벨 추출
            labels = self._extract_labels(parsed)
            
            # 통계 계산
            stats = self._calculate_sch_statistics(parts, sheets, wires, labels)
            
            return {
                "file_type": "schematic",
                "format": "kicad",
                "version": version,
                "parts": parts,
                "nets": nets, # <--- 반환값에 nets 추가!
                "sheets": sheets,
                "power_nets": power_nets,
                "wires": wires,
                "labels": labels,
                "statistics": stats,
                "raw_structure": {
                    "has_parts": len(parts) > 0,
                    "has_sheets": len(sheets) > 0
                }
            }
        
        except Exception as e:
            return {
                "error": f"파일 분석 오류: {str(e)}",
                "file_type": "schematic"
            }
    
    def parse_pcb_file(self, content: str) -> Dict[str, Any]:
        """
        .kicad_pcb (PCB) 파일 파싱
        
        Returns:
            {
                "file_type": "pcb",
                "version": str,
                "elements": [...],
                "nets": [...],
                "tracks": [...],
                "statistics": {...}
            }
        """
        try:
            parsed = SExpressionParser.parse(content)
            
            if not parsed or parsed[0] != 'kicad_pcb':
                return {
                    "error": "유효한 KiCad PCB 파일이 아닙니다",
                    "file_type": "pcb"
                }
            
            # 버전 추출
            version = self._find_value(parsed, 'version')
            
            # Footprint (부품 배치) 추출
            footprints = self._extract_footprints(parsed)
            
            # Net 추출
            nets = self._extract_nets(parsed)
            
            # Track (배선) 추출
            tracks = self._extract_tracks(parsed)
            
            # Via 추출
            vias = self._extract_vias(parsed)
            
            # 통계 계산
            stats = self._calculate_pcb_statistics(footprints, nets, tracks, vias)
            
            return {
                "file_type": "pcb",
                "format": "kicad",
                "version": version,
                "elements": footprints,
                "nets": nets,
                "tracks": tracks,
                "vias": vias,
                "statistics": stats,
                "raw_structure": {
                    "has_elements": len(footprints) > 0,
                    "has_nets": len(nets) > 0
                }
            }
        
        except Exception as e:
            return {
                "error": f"파일 분석 오류: {str(e)}",
                "file_type": "pcb"
            }
    
    def _find_value(self, parsed: List, key: str) -> Any:
        """중첩 리스트에서 키에 해당하는 값 찾기"""
        if not isinstance(parsed, list):
            return None
        
        for item in parsed:
            if isinstance(item, list) and len(item) >= 2 and item[0] == key:
                return item[1]
        
        return None
    
    def _find_all(self, parsed: List, key: str) -> List:
        """중첩 리스트에서 키에 해당하는 모든 항목 찾기"""
        results = []
        
        if not isinstance(parsed, list):
            return results
        
        for item in parsed:
            if isinstance(item, list) and len(item) >= 1 and item[0] == key:
                results.append(item)
        
        return results
    
    def _find_nested(self, parsed: List, key: str) -> List:
        """재귀적으로 모든 키 찾기"""
        results = []
        
        def search(node):
            if not isinstance(node, list):
                return
            
            if len(node) >= 1 and node[0] == key:
                results.append(node)
            
            for item in node:
                if isinstance(item, list):
                    search(item)
        
        search(parsed)
        return results
    
    def _extract_symbol_instances(self, parsed: List) -> List[Dict[str, Any]]:
        """symbol_instances에서 부품 정보 추출 (hierarchical 구조)"""
        parts = []
        
        # symbol_instances 섹션 찾기
        symbol_instances = self._find_all(parsed, 'symbol_instances')
        
        for section in symbol_instances:
            paths = self._find_all(section, 'path')
            
            for path in paths:
                part_info = {
                    "path": path[1] if len(path) > 1 else "",
                    "reference": "",
                    "value": "",
                    "footprint": "",
                    "unit": 1,
                    "type": "unknown"
                }
                
                for item in path:
                    if isinstance(item, list):
                        if item[0] == 'reference' and len(item) > 1:
                            part_info["reference"] = item[1]
                            part_info["name"] = item[1]  # 호환성
                            part_info["type"] = _identify_component_type(item[1])
                        elif item[0] == 'value' and len(item) > 1:
                            part_info["value"] = item[1]
                        elif item[0] == 'footprint' and len(item) > 1:
                            part_info["footprint"] = item[1]
                        elif item[0] == 'unit' and len(item) > 1:
                            part_info["unit"] = item[1]
                
                # 전원 심볼(#으로 시작) 제외 옵션
                if not part_info["reference"].startswith("#"):
                    parts.append(part_info)
                else:
                    # 전원 심볼도 별도로 추가 (타입 표시)
                    part_info["type"] = "power_symbol"
                    parts.append(part_info)
        
        return parts
    
    def _extract_symbols(self, parsed: List) -> List[Dict[str, Any]]:
        """symbol 태그에서 부품 정보 추출 (flat 구조)"""
        parts = []
        
        # parsed[0]이 'kicad_sch'이고, 나머지가 자식들
        if not parsed or not isinstance(parsed, list) or len(parsed) == 0:
            return parts
        
        # kicad_sch의 직접 자식 중 symbol 찾기
        for item in parsed:
            if not isinstance(item, list) or len(item) == 0:
                continue
            
            if item[0] == 'symbol':
                # (symbol (lib_id ...) (at ...) ...)
                part_info = {
                    "lib_id": "",
                    "reference": "",
                    "value": "",
                    "footprint": "",
                    "unit": 1,
                    "position": {"x": 0, "y": 0, "rotation": 0},
                    "type": "unknown"
                }
                
                # lib_id 추출
                lib_id = self._find_value(item, 'lib_id')
                if lib_id:
                    part_info["lib_id"] = lib_id
                
                # at (위치) - 직접 자식에서 찾기 (recursive 아님)
                at_list = []
                for child in item:
                    if isinstance(child, list) and len(child) >= 3 and child[0] == 'at':
                        at_list.append(child)
                        break
                
                if at_list and len(at_list[0]) >= 3:
                    try:
                        part_info["position"]["x"] = float(at_list[0][1])
                        part_info["position"]["y"] = float(at_list[0][2])
                        if len(at_list[0]) >= 4:
                            part_info["position"]["rotation"] = float(at_list[0][3])
                    except (ValueError, TypeError):
                        pass
                
                # unit
                unit = self._find_value(item, 'unit')
                if unit:
                    part_info["unit"] = unit
                
                # property에서 reference, value, footprint 추출
                properties = self._find_all(item, 'property')
                for prop in properties:
                    if len(prop) >= 3:
                        prop_name = prop[1]
                        prop_value = prop[2]
                        
                        if prop_name == 'Reference':
                            part_info["reference"] = prop_value
                            part_info["name"] = prop_value
                            part_info["type"] = _identify_component_type(prop_value)
                        elif prop_name == 'Value':
                            part_info["value"] = prop_value
                        elif prop_name == 'Footprint':
                            part_info["footprint"] = prop_value
                
                # 전원 심볼 처리
                if part_info["reference"].startswith("#"):
                    part_info["type"] = "power_symbol"
                
                parts.append(part_info)
        
        return parts
    
    def _extract_sheets(self, parsed: List) -> List[Dict[str, Any]]:
        """시트 정보 추출"""
        sheets = []
        
        sheet_items = self._find_all(parsed, 'sheet')
        
        for sheet in sheet_items:
            sheet_info = {
                "name": "",
                "file": "",
                "uuid": "",
                "position": {"x": 0, "y": 0},
                "size": {"width": 0, "height": 0}
            }
            
            # at (위치)
            at = self._find_value(sheet, 'at')
            if at:
                # at이 리스트로 올 수도 있음
                at_list = self._find_all(sheet, 'at')
                if at_list and len(at_list[0]) >= 3:
                    sheet_info["position"] = {
                        "x": at_list[0][1],
                        "y": at_list[0][2]
                    }
            
            # size
            size_list = self._find_all(sheet, 'size')
            if size_list and len(size_list[0]) >= 3:
                sheet_info["size"] = {
                    "width": size_list[0][1],
                    "height": size_list[0][2]
                }
            
            # uuid
            uuid_val = self._find_value(sheet, 'uuid')
            if uuid_val:
                sheet_info["uuid"] = uuid_val
            
            # property에서 이름과 파일 추출
            properties = self._find_all(sheet, 'property')
            for prop in properties:
                if len(prop) >= 3:
                    prop_name = prop[1]
                    prop_value = prop[2]
                    if prop_name == "Sheet name":
                        sheet_info["name"] = prop_value
                    elif prop_name == "Sheet file":
                        sheet_info["file"] = prop_value
            
            sheets.append(sheet_info)
        
        return sheets
    
    def _calculate_sch_statistics(
        self,
        parts: List[Dict], 
        sheets: List[Dict],
        wires: List[Dict],
        labels: List[Dict]
    ) -> Dict[str, Any]:
        """회로도 통계 계산"""
        # 부품 타입별 카운트 (전원 심볼 제외)
        type_counts = {}
        real_parts = []
        
        for part in parts:
            part_type = part.get('type', 'unknown')
            if part_type != 'power_symbol':
                real_parts.append(part)
                type_counts[part_type] = type_counts.get(part_type, 0) + 1
        
        return {
            "total_parts": len(real_parts),
            "total_symbols": len(parts),  # 전원 심볼 포함
            "total_sheets": len(sheets),
            "total_wires": len(wires),
            "total_labels": len(labels),
            "component_types": type_counts,
            "power_symbols": len(parts) - len(real_parts)
        }
    
    def _calculate_pcb_statistics(
        self,
        footprints: List[Dict],
        nets: List[Dict],
        tracks: List[Dict],
        vias: List[Dict]
    ) -> Dict[str, Any]:
        """PCB 통계 계산"""
        # 부품 타입별 카운트
        type_counts = {}
        for fp in footprints:
            fp_type = fp.get('type', 'unknown')
            type_counts[fp_type] = type_counts.get(fp_type, 0) + 1
        
        # 트랙 총 길이 계산
        total_length = 0
        for track in tracks:
            start = track.get('start', {})
            end = track.get('end', {})
            dx = end.get('x', 0) - start.get('x', 0)
            dy = end.get('y', 0) - start.get('y', 0)
            length = (dx**2 + dy**2) ** 0.5
            total_length += length
        
        return {
            "total_elements": len(footprints),
            "total_nets": len(nets),
            "total_tracks": len(tracks),
            "total_vias": len(vias),
            "component_types": type_counts,
            "total_track_length_mm": round(total_length, 2),
            "average_track_length_mm": round(total_length / len(tracks), 2) if tracks else 0
        }

    def parse_kicad_file_method(self, content: str, file_extension: str) -> Dict[str, Any]:
        """
        KiCad 파일 확장자에 따라 적절한 파서 호출
        
        Args:
            content: 파일 내용
            file_extension: '.kicad_sch' 또는 '.kicad_pcb'
        
        Returns:
            파싱된 구조화된 데이터
        """
        
        ext = file_extension.lower()
        
        if ext == '.kicad_sch' or ext == 'kicad_sch':
            return self.parse_sch_file(content)
        elif ext == '.kicad_pcb' or ext == 'kicad_pcb':
            return self.parse_pcb_file(content)
        else:
            return {
                "error": f"지원하지 않는 파일 형식: {file_extension}",
                "file_type": "unknown"
            }
    
    def _extract_sch_nets(self, parsed: List) -> List[Dict[str, Any]]:
        """Schematic 파일에서 명시적인 net 정의 추출"""
        nets = []
        
        # (net (code 1) (name "+5V") (node ...) (node ...)) 구조 찾기
        net_items = self._find_all(parsed, 'net')
        
        for net_item in net_items:
            # net_item 구조: ['net', ['code', 1], ['name', '+5V'], ['node', ...], ...]
            net_info = {
                "code": 0,
                "name": "",
                "connections": []
            }
            
            # code 추출
            code = self._find_value(net_item, 'code')
            if code: net_info["code"] = code
            
            # name 추출
            name = self._find_value(net_item, 'name')
            if name: net_info["name"] = name
            
            # node (연결된 부품) 추출
            nodes = self._find_all(net_item, 'node')
            for node in nodes:
                # (node (ref "R1") (pin "1") ...)
                ref = self._find_value(node, 'ref')
                pin = self._find_value(node, 'pin')
                if ref and pin:
                    net_info["connections"].append({
                        "part": ref,
                        "pin": str(pin)
                    })
            
            # 연결 정보가 있는 net만 추가
            if net_info["connections"]:
                nets.append(net_info)
        
        return nets
    
    def _extract_wires(self, parsed: List) -> List[Dict[str, Any]]:
        """wire 정보 추출 - S-expression 형식 직접 파싱"""
        wires = []
        
        # 직접 순회하여 wire 항목 찾기
        if isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, list) and len(item) > 0 and item[0] == 'wire':
                    wire_info = {"points": []}
                    
                    # wire 내부에서 pts 찾기
                    for sub_item in item:
                        if isinstance(sub_item, list) and len(sub_item) > 0 and sub_item[0] == 'pts':
                            # pts 내부의 모든 xy 좌표 추출
                            for coord in sub_item:
                                if isinstance(coord, list) and len(coord) >= 3 and coord[0] == 'xy':
                                    try:
                                        x = float(coord[1])
                                        y = float(coord[2])
                                        wire_info["points"].append({"x": x, "y": y})
                                    except (ValueError, TypeError):
                                        pass
                    
                    if wire_info["points"]:
                        wires.append(wire_info)
        
        return wires
    
    def _extract_labels(self, parsed: List) -> List[Dict[str, Any]]:
        """label 정보 추출"""
        labels = []
        
        # 다양한 라벨 타입
        label_types = ['label', 'global_label', 'hierarchical_label']
        
        for label_type in label_types:
            label_items = self._find_nested(parsed, label_type)
            
            for label in label_items:
                if len(label) >= 2:
                    label_info = {
                        "type": label_type,
                        "name": label[1] if isinstance(label[1], str) else "",
                        "position": {"x": 0, "y": 0}
                    }
                    
                    at_list = self._find_all(label, 'at')
                    if at_list and len(at_list[0]) >= 3:
                        label_info["position"] = {
                            "x": at_list[0][1],
                            "y": at_list[0][2]
                        }
                    
                    labels.append(label_info)
        
        return labels
    
    def _extract_footprints(self, parsed: List) -> List[Dict[str, Any]]:
        """PCB footprint 추출"""
        footprints = []
        
        fp_items = self._find_nested(parsed, 'footprint')
        
        for fp in fp_items:
            if len(fp) >= 2:
                fp_info = {
                    "library": fp[1] if isinstance(fp[1], str) else "",
                    "position": {"x": 0, "y": 0, "rotation": 0},
                    "reference": "",
                    "value": "",
                    "type": "unknown"
                }
                
                # at (위치)
                at_list = self._find_all(fp, 'at')
                if at_list and len(at_list[0]) >= 3:
                    fp_info["position"]["x"] = at_list[0][1]
                    fp_info["position"]["y"] = at_list[0][2]
                    if len(at_list[0]) >= 4:
                        fp_info["position"]["rotation"] = at_list[0][3]
                
                # fp_text에서 reference, value 추출
                fp_texts = self._find_all(fp, 'fp_text')
                for fp_text in fp_texts:
                    if len(fp_text) >= 3:
                        text_type = fp_text[1]
                        text_value = fp_text[2]
                        if text_type == 'reference':
                            fp_info["reference"] = text_value
                            fp_info["name"] = text_value
                            fp_info["type"] = _identify_component_type(text_value)
                        elif text_type == 'value':
                            fp_info["value"] = text_value
                
                footprints.append(fp_info)
        
        return footprints
    
    def _extract_nets(self, parsed: List) -> List[Dict[str, Any]]:
        """PCB net 추출"""
        nets = []
        
        net_items = self._find_all(parsed, 'net')
        
        for net in net_items:
            if len(net) >= 3:
                net_info = {
                    "id": net[1],
                    "name": net[2]
                }
                nets.append(net_info)
        
        return nets
    
    def _extract_tracks(self, parsed: List) -> List[Dict[str, Any]]:
        """PCB track (segment) 추출"""
        tracks = []
        
        segment_items = self._find_nested(parsed, 'segment')
        
        for seg in segment_items:
            track_info = {
                "start": {"x": 0, "y": 0},
                "end": {"x": 0, "y": 0},
                "width": 0,
                "layer": "",
                "net": 0
            }
            
            start = self._find_all(seg, 'start')
            if start and len(start[0]) >= 3:
                track_info["start"] = {"x": start[0][1], "y": start[0][2]}
            
            end = self._find_all(seg, 'end')
            if end and len(end[0]) >= 3:
                track_info["end"] = {"x": end[0][1], "y": end[0][2]}
            
            width = self._find_value(seg, 'width')
            if width:
                track_info["width"] = width
            
            layer = self._find_value(seg, 'layer')
            if layer:
                track_info["layer"] = layer
            
            net = self._find_value(seg, 'net')
            if net:
                track_info["net"] = net
            
            tracks.append(track_info)
        
        return tracks
    
    def _extract_vias(self, parsed: List) -> List[Dict[str, Any]]:
        """PCB via 추출"""
        vias = []
        
        via_items = self._find_nested(parsed, 'via')
        
        for via in via_items:
            via_info = {
                "position": {"x": 0, "y": 0},
                "size": 0,
                "drill": 0,
                "layers": [],
                "net": 0
            }
            
            at = self._find_all(via, 'at')
            if at and len(at[0]) >= 3:
                via_info["position"] = {"x": at[0][1], "y": at[0][2]}
            
            size = self._find_value(via, 'size')
            if size:
                via_info["size"] = size
            
            drill = self._find_value(via, 'drill')
            if drill:
                via_info["drill"] = drill
            
            layers = self._find_all(via, 'layers')
            if layers and len(layers[0]) > 1:
                via_info["layers"] = layers[0][1:]
            
            net = self._find_value(via, 'net')
            if net:
                via_info["net"] = net
            
            vias.append(via_info)
        
        return vias
    
    def _identify_power_nets(self, parts: List[Dict]) -> List[str]:
        """전원 네트 식별"""
        power_keywords = [
            'VCC', 'VDD', 'VEE', 'VSS',
            'GND', 'AGND', 'DGND',
            '+5V', '+3.3V', '+3V3', '+12V', '+24V',
            '-5V', '-12V', '-24V',
            'VBAT', 'VBUS', 'VIN', 'VPP'
        ]
        
        power_nets = set()
        
        for part in parts:
            value = part.get('value', '').upper()
            for keyword in power_keywords:
                if keyword in value:
                    power_nets.add(part.get('value', ''))
                    break
        
        return list(power_nets)


# Public API: Compatibility wrapper for external modules
def identify_component_type(reference: str) -> str:
    """Compatibility wrapper for identifying component type from reference."""
    return _identify_component_type(reference)


def detect_hierarchical_sheets(content: str) -> Dict[str, Any]:
    """
    회로도 파일에서 하위 시트(계층 구조) 감지
    S-expression 파싱을 통한 정확한 감지
    """
    try:
        import re
        sheets = []
        
        # 패턴: "Sheet file" 혹은 "Sheetfile" (KiCad 구버전/표기 차이 모두 허용, 대소문자 무시)
        pattern = r'"Sheet\s*file"\s+"([^\"]+\.kicad_sch)"|"Sheetfile"\s+"([^\"]+\.kicad_sch)"'
        matches = re.findall(pattern, content, flags=re.IGNORECASE)
        
        for m1, m2 in matches:
            candidate = m1 or m2
            if candidate:
                sheets.append(candidate)
        
        sheets = list(set(sheets))  # 중복 제거
        is_hierarchical = len(sheets) > 0
        
        print(f"[DEBUG detect_hierarchical_sheets] Found {len(sheets)} sheets: {sheets}")
        
        return {
            "is_hierarchical": is_hierarchical,
            "sheet_count": len(sheets),
            "required_sheets": sheets,
            "message": f"{len(sheets)}개의 하위 시트 필요: {', '.join(sheets)}" if sheets else "단일 시트 파일"
        }
    except Exception as e:
        print(f"[ERROR detect_hierarchical_sheets] {str(e)}")
        return {
            "is_hierarchical": False,
            "error": str(e),
            "required_sheets": [],
            "message": "계층 구조 분석 실패"
        }


def parse_kicad_file(content: str, extension: str = '.kicad_sch'):
    """
    Compatibility wrapper: parse KiCad content based on extension.
    - If extension indicates schematic (.sch/.kicad_sch) -> parse_sch_file
    - If extension indicates pcb (.kicad_pcb/.brd) -> parse_pcb_file
    """
    ext = (extension or '').lower()
    parser = KicadParser()
    try:
        if 'sch' in ext:
            return parser.parse_sch_file(content)
        elif 'pcb' in ext or 'brd' in ext:
            return parser.parse_pcb_file(content)
        else:
            # Try schematic parser by default
            return parser.parse_sch_file(content)
    except Exception as e:
        return {"error": str(e)}