#!/usr/bin/env python3
"""
circuit_validator.py의 _detect_output_conflict_by_coordinates 함수를 개선
"""
import sys

# 읽기
with open('backend/app/services/circuit_validator.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 개선된 함수
new_function = '''    @staticmethod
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
        return None'''

# 시작 포인트 찾기
start_marker = '    @staticmethod\n    def _detect_output_conflict_by_coordinates(parts: List[Dict], wires: List[Dict]) -> Dict:'
end_marker = 'return None\n    \n'

# 함수 시작점 찾기
start_idx = content.find(start_marker)
if start_idx == -1:
    print("❌ 함수 시작점을 찾을 수 없습니다")
    sys.exit(1)

# 함수 끝점 찾기 (다음 @staticmethod 또는 class 끝)
next_func_idx = content.find('\n    @staticmethod', start_idx + len(start_marker))
next_class_end = content.find('\nclass ', start_idx + len(start_marker))

if next_func_idx == -1:
    end_idx = len(content)
elif next_class_end != -1 and next_class_end < next_func_idx:
    end_idx = next_class_end
else:
    end_idx = next_func_idx

# 교체
new_content = content[:start_idx] + new_function + '\n' + content[end_idx:]

# 저장
with open('backend/app/services/circuit_validator.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("✅ 함수가 성공적으로 교체되었습니다")
